"""Claude Code agent teams: a lead spawns named teammates, which coordinate through a shared task list and a mailbox.

    task -> [team-lead] (full tools + spawn_teammate + task tools + send_message)
              spawn_teammate(name, prompt): a new session that starts with only the working directory and the
                  lead's spawn prompt (no lead history); it runs at once, in parallel, in the same directory
              task list: pending / in_progress / completed; a task with unfinished blockers is blocked;
                  teammates self-claim unassigned, unblocked tasks (atomic claim), the lead may assign any
                  task, completing a task unblocks its dependents
              mailbox: send_message to one member by name; delivered with the recipient's next tool result,
                  or, if the recipient is idle, as the prompt of a new turn
            a teammate that stops goes idle and the lead is notified with its final message (or its error);
            the lead, when idle, is woken by each notification or message
    -> everyone idle with no mail -> [team-lead] gives the final answer   (benchmark adapter)

Source: Anthropic, "Orchestrate teams of Claude Code sessions", code.claude.com/docs/en/agent-teams.
See SOURCE.md for the mapping, parameters and deviations.
"""
CATEGORY = "swarm"
import json
import threading

from swarmbench import ARR, INT, STR, BudgetExceeded, Tool, enum, obj

LEAD = "team-lead"
CONFIG = ".swarm/team/config.json"
MAX_LEAD_WAKES = 12      # not specified by the source; caps how often an idle lead is woken
MAX_TEAMMATE_TURNS = 8   # not specified by the source; caps how many turns (initial + wakes) a teammate runs

LEAD_PROMPT = (
    "You are the lead of an agent team working on a task in a shared working directory. You spawn teammates, "
    "coordinate their work through a shared task list and direct messages, and synthesize their results. Each "
    "teammate is a separate agent with its own context: it starts with the working directory and the spawn prompt "
    "you write, and none of your conversation, so put the task-specific details it needs in that prompt. You "
    "choose how many teammates to spawn; 3-5 suits most work, more teammates mean more coordination overhead, and "
    "three focused teammates often outperform five scattered ones. Teams work best when teammates can work "
    "independently. Break the work into tasks on the shared list: self-contained units with a clear deliverable "
    "(too small and coordination costs more than it saves; too large and teammates work too long without "
    "checking in). Having 5-6 tasks per teammate keeps everyone productive and lets you reassign work if someone "
    "gets stuck. Record dependencies, so a task stays blocked until the tasks it needs are completed. Assign tasks "
    "to teammates or let them claim tasks themselves; you can also assign a blocked task. Two teammates editing "
    "the same file overwrite each other, so split the work so that each teammate owns different files. While the "
    "team works, wait for your teammates to complete their tasks instead of doing them yourself: check progress, "
    "answer messages, redirect approaches that are not working, and update a task's status if a teammate finished "
    "the work but did not mark it. When a teammate stops you are notified with its final message. Messages and "
    "notifications arrive with your tool results, or start a new turn for you when you are idle."
)
TEAMMATE_PROMPT = (
    "You are {me}, a teammate in an agent team. The team lead, named team-lead, spawned you and coordinates the "
    "team; the other teammates work at the same time as you, each in its own session, in the same working "
    "directory. Your spawn prompt is all you know of the lead's conversation. Team members are listed in "
    f"{CONFIG}. The team shares a task list: tasks are pending, in progress or completed, and a task that depends "
    "on unfinished tasks is blocked. Claim a task by making yourself its owner (the claim fails if another member "
    "owns it); you cannot claim a blocked task, but the lead can assign one to you. When you finish a task, mark "
    "it completed (tasks that depend on it unblock automatically), then pick up the next unassigned, unblocked "
    "task on your own. You can add tasks. You can message the lead or any teammate by name, one recipient per "
    "message: share findings, ask for what you need, and challenge findings you think are wrong. Messages to you "
    "arrive with your tool results, or start a new turn for you when you are idle. Do not edit files another "
    "teammate is working on. When you stop, the lead is notified automatically with your final message, so end "
    "with a clear report of what you did and found."
)
STATUSES = ("pending", "in_progress", "completed")


class Team:
    def __init__(self, ctx):
        self.ctx, self.cv = ctx, threading.Condition()
        self.tasks, self.lead_inbox, self.members, self.threads = [], [], {}, []  # members: name -> dict
        self.stopping, self.error = False, None

    # -- state helpers (call with self.cv held) --------------------------------
    def blockers(self, t):
        return [d for d in t["blocked_by"] if self.tasks[d - 1]["status"] not in ("completed", "deleted")]

    def line(self, t):
        b = self.blockers(t) if t["status"] != "completed" else []
        return (f"#{t['id']} [{t['status']}" + (f", owner {t['owner']}" if t["owner"] else "")
                + (f", blocked by {b}" if b else "") + f"] {t['subject']}")

    def show(self):
        return "\n".join(self.line(t) for t in self.tasks if t["status"] != "deleted") or "(no tasks)"

    def inbox(self, me):
        return self.lead_inbox if me == LEAD else self.members[me]["inbox"]

    def pop_mail(self, me):
        box = self.inbox(me)
        msgs, box[:] = list(box), []
        return "\n\n".join(f"Message from {s} (another agent on the team):\n{text}" if s else f"[Notification] {text}"
                           for s, text in msgs)

    def quiet(self):  # no teammate running or about to wake
        return all(m["state"] == "stopped" or (m["state"] == "idle" and not m["inbox"]) for m in self.members.values())

    def write_config(self):
        members = [{"name": LEAD, "agentType": "team-lead"}] + [{"name": n} for n in self.members]
        self.ctx.workspace.write(CONFIG, json.dumps({"members": members}, indent=2))

    # -- tools -------------------------------------------------------------------
    def tools(self, me, base):
        def task(a):
            if not 0 < a["task"] <= len(self.tasks) or self.tasks[a["task"] - 1]["status"] == "deleted":
                raise ValueError(f"no task #{a['task']}")
            return self.tasks[a["task"] - 1]

        def create(a):
            self.tasks.append(dict(id=len(self.tasks) + 1, subject=a["subject"], description=a["description"],
                                   status="pending", owner="", blocked_by=[]))
            return f"created task #{len(self.tasks)}"

        def get(a):
            t = task(a)
            return f"{self.line(t)}\n{t['description']}"

        def update(a):
            t, notes = task(a), []
            status, owner = a["status"], a["owner"].strip()
            for d in a["add_blocked_by"]:
                if d != t["id"] and 0 < d <= len(self.tasks) and d not in t["blocked_by"]:
                    t["blocked_by"].append(d)
            if a["description"]:
                t["description"] = a["description"]
            if owner and owner != t["owner"]:
                if me != LEAD and owner != me:
                    return "not updated: only the lead assigns tasks to others; you can claim a task for yourself"
                if owner != LEAD and owner not in self.members:
                    return f"not updated: no team member named {owner}"
                if me != LEAD and t["owner"]:
                    return f"claim failed: task #{t['id']} is owned by {t['owner']}"
                if me != LEAD and self.blockers(t):
                    return f"claim failed: task #{t['id']} is blocked by {self.blockers(t)}"
                t["owner"] = owner
            if status == "in_progress" and me != LEAD and not t["owner"]:
                if self.blockers(t):
                    return f"claim failed: task #{t['id']} is blocked by {self.blockers(t)}"
                t["owner"] = me
            if status != "unchanged":
                was_done, t["status"] = t["status"] == "completed", status
                if status == "completed" and not was_done:
                    freed = [u["id"] for u in self.tasks if t["id"] in u["blocked_by"]
                             and u["status"] == "pending" and not self.blockers(u)]
                    notes.append(f"now unblocked: {freed}" if freed else "")
            return f"updated: {self.line(t)} {' '.join(notes)}".strip()

        def send(a):
            to = a["to"].strip()
            if to == me or (to != LEAD and to not in self.members):
                return f"not sent: recipients are {[n for n in [LEAD, *self.members] if n != me]}"
            if to != LEAD and self.members[to]["state"] == "stopped":
                return f"not sent: {to} has stopped"
            self.inbox(to).append((me, a["text"]))
            return f"sent to {to}"

        tools = list(base) + [
            Tool("task_create", "Create a new task in the shared task list.", obj(subject=STR, description=STR), create),
            Tool("task_get", "Get the full details of one task.", obj(task=INT), get),
            Tool("task_list", "List all tasks with their status, owner and blockers.", obj(), lambda a: self.show()),
            Tool("task_update", "Update a task. status: 'unchanged' or a new status ('deleted' removes the task). "
                 "owner: a member name to set as owner (yourself to claim it), or empty to leave it. add_blocked_by: "
                 "ids of tasks that must be completed first. description: new details, or empty to leave them. "
                 "Changing the owner does not send a message.",
                 obj(task=INT, status=enum("unchanged", *STATUSES, "deleted"), owner=STR, add_blocked_by=ARR(INT),
                     description=STR), update),
            Tool("send_message", "Send a message to one team member by name (one message per recipient).",
                 obj(to=STR, text=STR), send),
        ]
        if me == LEAD:
            tools.append(Tool("spawn_teammate", "Spawn a named teammate. It starts working at once on your prompt, "
                              "which is all the context it gets from you.", obj(name=STR, prompt=STR), self.spawn))
        return tools

    def wrap(self, me, tools, holder):
        """Every tool call is atomic on team state, delivers waiting mail between tool calls, and stops the turn
        once the team is shutting down (the agent finishes its current tool call first)."""
        def wrapped(t):
            def call(a):
                if t.name in ("list_files", "read_file", "write_file", "run_python"):
                    out = t.fn(a)
                    with self.cv:
                        mail = self.pop_mail(me)
                else:
                    with self.cv:
                        out, mail = t.fn(a), self.pop_mail(me)
                        self.cv.notify_all()
                if self.stopping and me != LEAD:
                    holder[0].end_turn()
                return str(out) + (f"\n\n[New messages]\n{mail}" if mail else "")
            return Tool(t.name, t.description, t.input_schema, call)
        return [wrapped(t) for t in tools]

    # -- teammates ---------------------------------------------------------------
    def spawn(self, a):  # called with self.cv held
        name = a["name"].strip()
        if not name or name == LEAD or name in self.members:
            return f"not spawned: choose a new name (taken: {[LEAD, *self.members]})"
        holder = [None]
        holder[0] = agent = self.ctx.agent(name, TEAMMATE_PROMPT.format(me=name), tier="worker",
                                           tools=self.wrap(name, self.tools(name, self.ctx.tools()), holder))
        self.members[name] = dict(agent=agent, inbox=[], state="running")
        self.write_config()
        th = threading.Thread(target=self.teammate_loop, args=(name, a["prompt"]), daemon=True)
        self.threads.append(th)
        th.start()
        return f"spawned {name}; it is working on your prompt now"

    def teammate_loop(self, name, prompt):
        m = self.members[name]
        for turn in range(MAX_TEAMMATE_TURNS):
            failed = False
            try:
                note = f"{name} went idle. Final message:\n{m['agent'].send(prompt)}"
            except BudgetExceeded as e:
                with self.cv:
                    self.error, self.stopping, m["state"] = e, True, "stopped"
                    self.cv.notify_all()
                return
            except Exception as e:
                note, failed = f"{name} failed: {type(e).__name__}: {e}", True
            with self.cv:
                for t in self.tasks:  # a teammate ending its turn with in-progress tasks marks them completed
                    if not failed and t["owner"] == name and t["status"] == "in_progress":
                        t["status"] = "completed"
                self.lead_inbox.append((None, note))
                m["state"] = "idle"
                self.cv.notify_all()
                if turn == MAX_TEAMMATE_TURNS - 1:
                    break
                self.cv.wait_for(lambda: m["inbox"] or self.stopping)
                if self.stopping:
                    break
                prompt, m["state"] = self.pop_mail(name), "running"
        with self.cv:
            m["state"] = "stopped"
            self.cv.notify_all()


def run(task, ctx):
    team, holder = Team(ctx), [None]
    holder[0] = lead = ctx.agent(LEAD, LEAD_PROMPT, tools=team.wrap(LEAD, team.tools(LEAD, ctx.tools()), holder))
    try:
        lead.send(f"# Task\n{task}\n\nCreate an agent team for this task: spawn teammates and coordinate them "
                  "through the shared task list.")
        for _ in range(MAX_LEAD_WAKES):
            with team.cv:
                team.cv.wait_for(lambda: team.lead_inbox or team.quiet() or team.error)
                if team.error or not team.lead_inbox:
                    break
                mail = team.pop_mail(LEAD)
            lead.send(mail)
    finally:
        with team.cv:
            team.stopping = True
            team.cv.notify_all()
        for th in list(team.threads):
            th.join()
    if team.error:
        raise team.error
    with team.cv:  # benchmark adapter: the run must end with an answer in the task's format
        status, mail = team.show(), team.pop_mail(LEAD)
    return lead.send(
        (f"[New messages]\n{mail}\n\n" if mail else "") + f"The team has stopped.\n\n# Task list\n{status}\n\n"
        "Synthesize the team's results into the answer to the original task. Your final message must give the "
        "final answer in exactly the format the task asks for.")
