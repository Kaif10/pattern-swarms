"""Cursor's recursive planners: planners own a scope and never code, isolated workers do one task each, and every handoff wakes the planner that asked.

    [root planner] owns the whole goal, read-only
        +-- create_task ------> queue --> [worker] in its own clone: does the task, pushes, writes one handoff
        +-- spawn_subplanner -> [subplanner] owns one slice, same tools (recursive); its report is its handoff
    each handoff goes to the planner that requested it, as a follow-up message, as soon as it arrives. The planner
    looks at the latest repo and may create more tasks. No judge, no integrator, no cycles: a planner has finished
    when it ends its turn with nothing outstanding, and the run has finished when the root planner has.
    upstream's final tree -> graded workspace; the root planner then states the final answer (benchmark adapter)

Source: Wilson Lin, "Towards self-driving codebases" (cursor.com/blog/self-driving-codebases, Feb 5, 2026),
section "The final system design". It supersedes the judge-based design of January 2026. See SOURCE.md.
"""
CATEGORY = "swarm"
import itertools
import queue
import threading
from concurrent.futures import ThreadPoolExecutor

from swarmbench import STR, Tool, obj
from swarmbench.gitrepo import SharedRepo

PLANNER = (
    "You are a planner. You own the entire scope you are given: understand the current state of the repository and "
    "deliver specific, targeted tasks that make progress toward the goal. You do no coding yourself.\n\n"
    "Tasks you create with create_task are picked up by workers. A worker sees only the text of its task, not the "
    "goal, you or anyone else, and works on its own copy of the repository, so each task must stand on its own. If "
    "your scope can be subdivided, spawn_subplanner hands a narrower slice to a subplanner that then fully owns it; "
    "do not also plan that slice yourself.\n\n"
    "Both tools return at once. End your turn when you have nothing more to delegate for now. When a worker or "
    "subplanner finishes, its handoff reaches you as a follow-up message, and your copy of the repository then shows "
    "the latest state. Decide each time what the handoff changes: create further tasks, or none. Pivot and challenge "
    "earlier assumptions, your own included, when the evidence calls for it. No partial results: if your scope is not "
    "complete and nothing is outstanding, create the task that is missing. When it is complete, end your turn with a "
    "report on your scope: what was done, and any notes, concerns, deviations and findings its owner should know."
)
WORKER = (
    "You are a worker, solely responsible for driving one task to completion. You work on your own copy of the "
    "repository; others push to the same upstream. Before you finish, git_push your changes; if the push is rejected, "
    "git_pull, resolve any conflicts yourself and push again. Unpushed work is lost. No TODOs, no partial "
    "implementations. Do not go outside the task to fix unrelated things.\n\n"
    "Your final message is your handoff, the only thing the requester will read from you. Include not just what was "
    "done, but important notes, concerns, deviations, findings, thoughts and feedback."
)
ANSWER = (  # benchmark adapter, not part of the source architecture
    "All work has finished and your copy of the repository shows its final state. Now give the final answer to the "
    "original task, in exactly the format it asks for."
)
MAX_TASKS = 16         # per run; source: hundreds of agents, no cap given
MAX_SUBPLANNERS = 4    # per run; source gives no number
SUBPLANNER_DEPTH = 2   # root -> subplanner -> sub-subplanner; source says recursive, no depth given
PUSH_REMINDERS = 2     # a worker that stops with unpushed work is told so this many times


class Aborted(Exception):
    """Another agent failed, so the run is being abandoned."""


class Swarm:
    def __init__(self, ctx, repo, pool):
        self.ctx, self.repo, self.pool = ctx, repo, pool
        self.lock, self.failed = threading.Lock(), threading.Event()
        self.task_ids, self.sub_ids = itertools.count(1), itertools.count(1)

    def worker(self, n: int, task: str) -> str:
        clone = self.repo.clone(f"worker-{n}")
        agent = self.ctx.agent(f"worker-{n}", WORKER, tools=self.ctx.tools(clone.ws) + clone.tools(), tier="worker")
        handoff = agent.run(task)
        for _ in range(PUSH_REMINDERS):
            if not clone.unpushed():
                return handoff
            handoff = agent.run("Your copy still has changes that are not in upstream. Push them (git_pull and resolve "
                                "conflicts if needed), or undo them if they should not be kept. Then write your "
                                "complete handoff again.")
        return handoff + ("\n\n[system] This worker's last changes were never pushed and are lost." if clone.unpushed() else "")

    def planner(self, name: str, prompt: str, depth: int):
        """Run a planner until it ends a turn with nothing outstanding. Returns (agent, report, clone)."""
        clone, inbox, pending = self.repo.clone(name), queue.Queue(), []

        def deliver(label, fn):
            try:
                if self.failed.is_set():
                    raise Aborted()
                inbox.put((label, fn()))
            except BaseException as e:  # hand it to the waiting planner's thread, so nobody waits forever
                self.failed.set()
                inbox.put((label, e))

        def create_task(a):
            with self.lock:
                n = next(self.task_ids)
                if n > MAX_TASKS:
                    return f"Not created: the limit of {MAX_TASKS} tasks for this run is reached."
                pending.append(n)
            self.pool.submit(deliver, f"Task {n}", lambda: self.worker(n, a["description"]))
            return f"Task {n} created."

        def spawn_subplanner(a):
            with self.lock:
                n = next(self.sub_ids)
                if n > MAX_SUBPLANNERS:
                    return f"Not started: the limit of {MAX_SUBPLANNERS} subplanners is reached. Plan this slice yourself."
                pending.append(n)
            sub = f"# The slice you own\n{a['scope']}"
            threading.Thread(target=deliver, daemon=True, args=(
                f"Subplanner {n}", lambda: self.planner(f"subplanner-{n}", sub, depth + 1)[1])).start()
            return f"Subplanner {n} started."

        tools = [t for t in self.ctx.tools(clone.ws) if t.name in ("list_files", "read_file")] + [
            Tool("create_task", "Create one specific, self-contained task for a worker. Returns immediately; the "
                 "worker's handoff reaches you later as a message.", obj(description=STR), create_task)]
        if depth < SUBPLANNER_DEPTH:
            tools.append(Tool("spawn_subplanner", "Hand one narrower slice of your scope to a subplanner that fully owns "
                              "it. It sees only what you write here. Returns immediately; its report reaches you later "
                              "as a message.", obj(scope=STR), spawn_subplanner))
        agent = self.ctx.agent(name, PLANNER, tools=tools)
        report, received = agent.run(prompt), 0
        while received < len(pending):
            batch = [inbox.get()]  # wait for the next handoff, then take any others already here
            while not inbox.empty():
                batch.append(inbox.get())
            for _, result in batch:
                if isinstance(result, BaseException):
                    raise result
            received += len(batch)
            clone.refresh()
            left = len(pending) - received
            report = agent.run("\n\n".join(f"# Handoff from {label}\n{text}" for label, text in batch)
                               + f"\n\n({left} of your tasks or subplanners still outstanding.)")
        return agent, report, clone


def run(task, ctx):
    repo = SharedRepo(ctx, "recursive_planners_git")
    with ThreadPoolExecutor(max_workers=ctx.config.max_parallel) as pool:
        root, _, clone = Swarm(ctx, repo, pool).planner("root-planner", f"# Goal\n{task}", 0)
    repo.adopt()
    clone.refresh()
    return root.run(ANSWER)
