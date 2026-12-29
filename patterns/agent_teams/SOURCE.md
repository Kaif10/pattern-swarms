# agent_teams: source mapping

Primary source: Anthropic, "Orchestrate teams of Claude Code sessions", https://code.claude.com/docs/en/agent-teams
(loaded as the raw Markdown page, https://code.claude.com/docs/en/agent-teams.md, read in full on 2026-11-29).
Supporting pages, also loaded raw: tools-reference.md (Task tools), hooks.md (TaskCompleted, TeammateIdle),
cross-session-messaging.md (message delivery), costs.md (agent team costs), all under https://code.claude.com/docs/en/.

## 1. Summary

Agent teams are an experimental Claude Code feature built by Anthropic. "One session acts as the team lead,
coordinating work, assigning tasks, and synthesizing results. Teammates work independently, each in its own
context window, and communicate directly with each other." A team has four parts: the team lead (the main
session, which spawns teammates), teammates (separate Claude Code instances), a shared task list whose tasks are
pending, in progress or completed and can depend on other tasks, and a mailbox for direct messages between agents.
Teammates self-claim unblocked tasks or are assigned tasks by the lead. When a teammate stops, the lead is notified
automatically with its final answer.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Lead is the main session and spawns teammates | "Team lead: The main Claude Code session that spawns teammates and coordinates work" | `team-lead` agent gets the task, full file tools, and `spawn_teammate(name, prompt)` |
| Spawning = Agent tool call with a name; no confirmation | "Claude launches a teammate when it calls the Agent tool with a `name` ... Claude Code doesn't ask you to confirm the launch." | `spawn_teammate` creates the agent and starts it on a thread at once |
| Lead picks the team size | "Claude decides the number of teammates to spawn based on your task" ; "There's no hard limit on the number of teammates" | no clamp; lead prompt paraphrases the 3-5 guidance |
| Teammate context at spawn | "A teammate also receives the spawn prompt from the lead. The lead's conversation history does not carry over." | teammate's first and only initial prompt is the lead's spawn prompt; it does not receive the task text unless the lead puts it there |
| Teammate default tools | "Claude Code adds `SendMessage` to that list, and ... `TaskCreate`, `TaskGet`, `TaskList`, and `TaskUpdate` too" | teammates get file tools + `send_message`, `task_create`, `task_get`, `task_list`, `task_update` |
| No nested teams | "teammates cannot spawn their own teammates. Only the lead can manage the team." | only the lead has `spawn_teammate` |
| Team config lists members | "The team config contains a `members` array ... The lead's entry always carries the agent type `team-lead` ... Teammates can read this file to discover other team members." | `.swarm/team/config.json` rewritten on each spawn; teammate prompt points to it |
| Task states and dependencies | "Tasks have three states: pending, in progress, and completed. A task can also depend on other tasks and shows as blocked in the task list until they're completed." | task fields: status, owner, blocked_by; list shows "blocked by [...]" for unfinished blockers |
| TaskUpdate scope | tools-reference: "Updates task status, dependencies, details, or deletes tasks." | `task_update(task, status, owner, add_blocked_by, description)`; status may be `deleted`; any existing task may be a blocker |
| Lead assigns, including blocked tasks | "Teammates don't self-claim a blocked task, but you or the lead can still assign it." ; "Lead assigns" | lead may set any task's owner to any member; teammates may only set themselves |
| Self-claim | "after finishing a task, a teammate picks up the next unassigned, unblocked task on its own" | teammate prompt says so; claiming an owned or blocked task is refused |
| Atomic claims | "Task claiming uses file locking to prevent race conditions" | every coordination tool call runs under one lock (threading.Condition) |
| Automatic unblocking | "when a teammate completes a task that other tasks depend on, it unblocks the dependent tasks without any action from you" | blockers are computed from status; completing reports "now unblocked: [...]" |
| Lead can fix task status | "update the task status manually or tell the lead to nudge the teammate" | any agent, including the lead, may change any task's status |
| In-progress tasks complete when a teammate's turn ends | hooks.md, TaskCompleted: "Runs when a task is being marked as completed. This fires in two situations: ... or when an agent team teammate finishes its turn with in-progress tasks." | when a teammate's turn ends normally, its in-progress tasks become completed (inferred from the hook description) |
| Direct messages, one recipient each | "send a message to one specific teammate by name. To reach everyone, send one message per recipient." | `send_message(to, text)`, no broadcast; any member can message any other or the lead |
| Automatic delivery | "when teammates send messages, they're delivered automatically to recipients." ; changelog.md: "a busy teammate or lead reads a message when its turn ends". | mail waits until the recipient's turn ends, then starts its next turn; an idle recipient is woken at once |
| Waking an idle teammate | "When Claude messages an in-process teammate that is no longer running, Claude Code brings it back in the same session, restores any conversation saved for it, and gives it the message as its next prompt." | idle teammate thread waits; a message resumes the same conversation with `send(mail)` |
| Messages are marked as from another agent | "Claude Code tells the receiving agent the message came from another Claude session, not from you." | mail is shown as "Message from X (another agent on the team)". (The quoted sentence was no longer on the docs page when rechecked on 2026-12-28.) |
| Idle notifications to the lead | "when a teammate finishes and stops, it automatically notifies the lead and includes its final answer in the notification. A teammate whose turn ends on an API error notifies the lead that it failed and includes the error text." | on turn end the lead's inbox gets "X went idle. Final message: ..."; on an exception, "X failed: <error>" |
| Lead woken by notifications | cross-session-messaging.md: "If the asking session is idle, Claude Code starts a new turn with the notice." (about idle notices between sessions) | when the lead has ended its turn, each batch of mail/notifications starts a new lead turn |
| Lead synthesizes | "Claude populates a shared task list ..., spawns teammates for each perspective, has them explore the problem, and synthesizes findings when finished." | lead prompt; final lead turn (see adapter) |
| Shutdown waits for the current call | "teammates finish their current request or tool call before shutting down" | at the end, a running teammate's loop stops right after its next tool result (`Agent.end_turn()`) |
| Prompt guidance | Best practices: give context in the spawn prompt; 3-5 teammates; size tasks; 5-6 tasks per teammate; wait for teammates; avoid file conflicts; monitor and steer; teammates "share and challenge each other's findings" | paraphrased in LEAD_PROMPT and TEAMMATE_PROMPT |
| Benchmark adapter (not in source) | none | when every teammate is idle or stopped and no mail is pending, the lead gets one last prompt to give the answer in the task's format |

## 3. Parameters

| parameter | value used | from source, or our choice |
|---|---|---|
| number of teammates | chosen by the lead, no cap | source: lead decides, "no hard limit"; prompt cites "Start with 3-5 teammates" |
| tasks per teammate | guidance only: "5-6 tasks per teammate" | source, not scaled (the lead decides; no enforced count) |
| MAX_LEAD_WAKES | 20 | our choice: the harness needs every loop capped; the source has no limit |
| MAX_TEAMMATE_TURNS | 12 (initial turn + wakes, per teammate) | our choice, same reason; once reached, the teammate stops and messages to it are refused |
| turns per agent conversation | harness default (Config.max_turns = 40) | harness |
| team config path | `.swarm/team/config.json` | source path is `~/.claude/teams/{team-name}/config.json`; moved under `.swarm/` by benchmark rule |
| lead name | `team-lead` | source gives `team-lead` as the lead's agent type; using it as the name is our choice |
| model / effort | one for all agents | harness rule (the source lets teammates use other models; not used) |

## 4. Deviations and omissions

- Benchmark adapter: the source has no final-answer step for a benchmark; one extra lead turn asks for the answer
  in the task's format.
- Hard caps on lead wakes and teammate turns (harness requires termination). The source has none.
- Assigning a task does not notify the assignee. The source does not say whether assignment sends a message;
  the tool description states that it does not, and the lead can message the teammate.
- Teammates are not woken when a task becomes unblocked or claimable; the source describes no such wake-up.
  (The earlier draft did this; removed.)
- Mailboxes and the task list are held in memory under a lock, not as JSON files; only the team config is
  written to disk, because the source says teammates read it to find members.
- Teammate system prompt: the product's default teammate system prompt is not published; ours describes only the
  mechanics the docs describe.
- Teammates run on Python threads started by the pattern (spawning is dynamic, which ctx.parallel's fixed list
  does not fit). All model calls still go through ctx.
- Run end: the product session ends when the user ends it; here the run ends when the lead is idle, every
  teammate is idle or stopped, and no mail is pending (or a cap is hit).
- Omitted, product-specific or user-driven: the human user talking to teammates; display modes (in-process
  panel, tmux/iTerm2 split panes); permission modes and prompts; plan mode and plan approval; hooks
  (TeammateIdle, TaskCreated, TaskCompleted as user hooks); subagent definitions for teammates; per-teammate
  models; shutdown requests (triggered by the user asking the lead; the end of the run stops all teammates, as
  the end of a session does); session resumption; `SendMessage` summaries and `notify_when_idle`; team cleanup.

- Corrected 2026-12-23, before any run was scored: messages were first delivered with the recipient's next tool
  result, following cross-session-messaging.md, which is about separate sessions.
- The docs page changed after this was built (checked 2026-12-26). It no longer says "Task claiming uses file locking to
  prevent race conditions" or "Teammates don't self-claim a blocked task", and now says each agent's mailbox is a JSON file
  under `~/.claude/teams/`. The four parts, self-claiming, automatic unblocking, messages and idle notices are unchanged.
- The Task tools depend on the model: the docs give them by default to Haiku 4.5, Sonnet 4.6, Opus 4.7 and earlier.
  Newer models coordinate by messages alone, so this pattern matches the default only for those models.

## 5. Results and limits reported by the source

The docs report no benchmark results. Stated costs and limits (https://code.claude.com/docs/en/agent-teams):

- "Agent teams add coordination overhead and use significantly more tokens than a single session. They work best
  when teammates can operate independently. For sequential tasks, same-file edits, or work with many
  dependencies, a single session or subagents are more effective."
- "Task status can lag: teammates sometimes fail to mark tasks as completed, which blocks dependent tasks."
- "The lead can stop early too, deciding the team is finished before all tasks are actually complete."
- "Sometimes the lead starts implementing tasks itself instead of waiting for teammates."
- "Teammates may stop after encountering errors instead of recovering." (No longer on the docs page when rechecked on 2026-12-28.)
- "Two teammates editing the same file leads to overwrites."
- "No nested teams: teammates cannot spawn their own teammates." ; "Lead is fixed" ; "One team per session".
- costs.md (https://code.claude.com/docs/en/costs): "Agent teams use approximately 7x more tokens than standard
  sessions when teammates run in plan mode".

## 6. Not verified

- Whether a claim on a blocked task is refused or only warned about. The page says teammates pick up "unblocked"
  tasks; a changelog fix mentions a warning. Ours refuses the claim.
- Whether TaskUpdate's owner change notifies the new owner, and the exact parameters of the Task tools beyond the
  one-line descriptions in tools-reference.
- That a teammate's in-progress tasks are marked completed when its turn ends is inferred from the TaskCompleted
  hook description; the agent-teams page itself does not state it.
- The contents of the product's default lead and teammate system prompts.
