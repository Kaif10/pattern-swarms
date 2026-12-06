# Agent teams (Claude Code)

> A lead session spawns named teammates that each run in their own context, coordinate through a shared task list with dependencies and exclusive claims, message each other directly, and report back to the lead when they go idle.

| | |
|---|---|
| **Built by** | Anthropic (an experimental Claude Code feature) |
| **Primary source** | [Orchestrate teams of Claude Code sessions](https://code.claude.com/docs/en/agent-teams) (Claude Code docs) |
| **Published evidence** | none; design guidance only, marked experimental |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 1 lead (`team-lead`) plus as many teammates as the lead spawns. The code sets no limit; the lead prompt suggests 3-5. |
| **Runs agents in parallel?** | Yes. Each teammate runs on its own Python thread from the moment it is spawned, at the same time as the lead and the other teammates. The code does not cap how many run at once. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Agent teams (Claude Code), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The lead creates tasks. Task 3 depends on task 1, so it stays blocked until task 1 is completed.
2. The lead spawns teammates. Each starts with only the lead's spawn prompt, not the lead's conversation.
3. Teammates claim tasks themselves, under a lock. A claims task 1.
4. B tries task 3 and is refused because it is blocked, so B claims task 2 instead.
5. Both work in the shared directory at the same time, on their own threads.
6. B completes task 2 and goes idle. The lead is notified with B's final message.
7. A completes task 1, which unblocks task 3, and messages B directly.
8. The message wakes the idle B in the same conversation. B claims and finishes task 3.
9. When everyone is idle and no mail is waiting, the lead gets one last turn to give the final answer.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz agent_teams`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

In the source's words: "One session acts as the team lead, coordinating work, assigning tasks, and synthesizing results. Teammates work independently, each in its own context window, and communicate directly with each other" ([source](https://code.claude.com/docs/en/agent-teams)). A team has four parts: the lead (the main session, which spawns teammates), the teammates (separate Claude Code instances), a shared task list whose tasks are pending, in progress or completed and can depend on other tasks, and a mailbox for direct messages between agents ([SOURCE.md, section 1](SOURCE.md)).

Teammates do not inherit the lead's context: "A teammate also receives the spawn prompt from the lead. The lead's conversation history does not carry over." Coordination therefore goes through shared state rather than through the lead alone: teammates claim unblocked tasks themselves ("after finishing a task, a teammate picks up the next unassigned, unblocked task on its own"), completing a task "unblocks the dependent tasks without any action from you", and "when a teammate finishes and stops, it automatically notifies the lead and includes its final answer in the notification" (all quotes from the [primary source](https://code.claude.com/docs/en/agent-teams), as recorded in [SOURCE.md](SOURCE.md)).

## Architecture

```mermaid
flowchart TD
    T["Task"] --> L["Lead: team-lead<br/>file tools, task tools,<br/>send_message, spawn_teammate"]
    L -- "spawn_teammate name, prompt" --> A["Teammate A<br/>own thread, own context"]
    L -- "spawn_teammate name, prompt" --> B["Teammate B<br/>own thread, own context"]
    subgraph TL["Shared task list, in memory, one lock"]
        P["pending, unblocked<br/>claimable"]
        BL["pending, blocked<br/>by unfinished tasks"]
        IP["in_progress<br/>one owner"]
        C["completed"]
    end
    BL -.->|"last blocker completed"| P
    P -- "teammate self-claims<br/>or lead assigns" --> IP
    BL -- "only the lead can assign" --> IP
    IP -- "marked completed, or<br/>owner's turn ends" --> C
    subgraph MB["Mailboxes, in memory"]
        LI["Lead inbox<br/>messages and idle notifications"]
        TI["Teammate inboxes<br/>direct messages"]
    end
    A -- "send_message, idle notification" --> LI
    B -- "send_message, idle notification" --> LI
    L -- "send_message" --> TI
    A -- "send_message" --> TI
    W["Shared working directory<br/>task files, .swarm/team/config.json"]
    A <--> W
    B <--> W
    L <--> W
    L --> F["Final answer<br/>extra lead turn, benchmark adapter"]
```

Mail waiting in an inbox is appended to the recipient's next tool result if it is running, or becomes the prompt of a new turn if it is idle. Teammates are not woken by task-list changes, only by messages.

## How a run works

1. **Lead created.** [`run`](pattern.py#L236) builds the lead, named [`LEAD`](pattern.py#L24) (`team-lead`), with [`LEAD_PROMPT`](pattern.py#L29) and the harness file tools (`list_files`, `read_file`, `write_file`, `run_python`) plus `task_create`, `task_get`, `task_list`, `task_update`, `send_message` and, for the lead only, `spawn_teammate` ([`Team.tools`](pattern.py#L99)). Its first message is the task plus "Create an agent team for this task: spawn teammates and coordinate them through the shared task list."
2. **Spawning.** [`Team.spawn`](pattern.py#L191) refuses an empty, duplicate or `team-lead` name; otherwise it creates a new agent with [`TEAMMATE_PROMPT`](pattern.py#L47), marks it `running`, rewrites the team config at [`CONFIG`](pattern.py#L25) (`.swarm/team/config.json`, a `members` array with the lead's entry carrying `agentType: team-lead`), and starts [`teammate_loop`](pattern.py#L205) on a new daemon thread. The teammate's first prompt is the lead's spawn prompt only; it does not see the task text unless the lead includes it.
3. **Atomic coordination.** [`Team.wrap`](pattern.py#L171) wraps every tool. Task, message and spawn tools run while holding one `threading.Condition` (`self.cv`), so claims cannot race. File tools run outside the lock. After every tool call, waiting mail for the caller is popped ([`pop_mail`](pattern.py#L85)) and appended to the tool result under `[New messages]`, with each message marked "Message from X (another agent on the team)" or "[Notification]".
4. **Task list.** Agents create tasks, add dependencies and claim or assign owners with `task_update` ([`update`](pattern.py#L114)). Completing a task reports which pending dependents are now unblocked. Rules are in [The task list](#the-task-list).
5. **Messaging.** [`send`](pattern.py#L144) puts one message in one named member's inbox. Sending to yourself, to an unknown name, or to a teammate that has stopped is refused. There is no broadcast.
6. **Teammate turns.** In `teammate_loop`, each turn is one `agent.send(prompt)`. When the turn ends normally, every `in_progress` task the teammate owns is marked `completed`, the lead's inbox gets "`<name>` went idle. Final message: ...", and the teammate becomes `idle`. If the turn raised an error, the notice is "`<name>` failed: ..." and its tasks are left as they are. An idle teammate waits until its inbox has mail (or the team is stopping); the mail then becomes the prompt of its next turn in the same conversation. After [`MAX_TEAMMATE_TURNS`](pattern.py#L27) (8) turns the teammate stops for good.
7. **Lead wakes.** After the lead's first turn ends, the loop at [pattern.py#L242](pattern.py#L242) waits until the lead's inbox has mail, the team is quiet, or an error occurred. Each batch of waiting mail becomes one new lead turn, at most [`MAX_LEAD_WAKES`](pattern.py#L26) (12) times. The team is quiet ([`quiet`](pattern.py#L91)) when every teammate is stopped, or idle with an empty inbox.
8. **Shutdown.** When the team is quiet with no lead mail, or the wake cap is reached, `stopping` is set. A teammate still running ends its turn right after its current tool call (`Agent.end_turn()` in [`core.py`](../../src/swarmbench/core.py)), and all threads are joined. If any agent hit the run's token budget (`BudgetExceeded`), the run re-raises it.
9. **Final answer (benchmark adapter).** The lead gets one last prompt with any remaining notifications, "The team has stopped.", the current task list, and an instruction to give the final answer in the task's format ([pattern.py#L257](pattern.py#L257)). Its reply is the run's answer.

Harness limits also apply to every agent: 40 model turns per `send` (`max_turns`) and a token budget per run (`budget_tokens`), both in [`core.py`](../../src/swarmbench/core.py).

## A run in sequence

```mermaid
sequenceDiagram
    participant H as Harness
    participant L as Lead
    participant TL as Task list
    participant A as Teammate A
    participant B as Teammate B
    H->>L: task
    L->>TL: task_create tasks 1, 2 and 3
    L->>TL: task_update task 3 add_blocked_by task 1
    L->>A: spawn_teammate with a spawn prompt
    L->>B: spawn_teammate with a spawn prompt
    Note over L: first lead turn ends, lead is idle
    par Teammate A
        A->>TL: task_update task 1 in_progress
        TL-->>A: claimed, owner A
    and Teammate B
        B->>TL: task_update task 3 owner B
        TL-->>B: claim failed, task 3 is blocked by task 1
        B->>TL: task_update task 2 owner B, in_progress
        TL-->>B: claimed, owner B
    end
    B->>TL: task_update task 2 completed
    B-->>L: notification, B went idle with final message
    Note over L: woken, new lead turn with the notification
    A->>TL: task_update task 1 completed
    TL-->>A: updated, now unblocked task 3
    A->>B: send_message, task 3 is unblocked
    Note over B: idle, the message starts a new turn
    B->>TL: claim task 3, work, mark completed
    loop each batch of mail wakes the idle lead, at most 12 wakes
        A-->>L: notification, A went idle
        B-->>L: notification, B went idle
        L->>TL: task_list to check progress
    end
    alt everyone idle or stopped and no mail pending
        Note over H: the team is quiet
    else the lead wake cap is reached
        H->>A: stop after the current tool call
        H->>B: stop after the current tool call
    end
    H->>L: team has stopped, task list, give the final answer
    L-->>H: final answer in the task's format
```

The diagram shows one possible interleaving. Because teammates run on separate threads, the order of claims, messages and notifications differs between runs. If any agent exhausts the run's token budget, the run raises an error instead of reaching the final prompt.

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Lead (`team-lead`) | The task, its own conversation, teammates' messages and idle or failure notifications, the task list, the working directory | `list_files`, `read_file`, `write_file`, `run_python`, `task_create`, `task_get`, `task_list`, `task_update`, `send_message`, `spawn_teammate` | See teammates' conversations; broadcast to all teammates in one message; message a teammate that has stopped; run more than 12 wake turns |
| Teammate | Only the lead's spawn prompt, messages sent to it, the task list, the team config and the working directory | `list_files`, `read_file`, `write_file`, `run_python`, `task_create`, `task_get`, `task_list`, `task_update`, `send_message` | Spawn teammates; assign a task to another member; claim a task another member owns; claim a blocked task; see the lead's conversation or the original task text unless the lead passes it on; run more than 8 turns |

## The task list

The list is held in memory as a Python list in [`Team`](pattern.py#L64); only the team config is written to disk. Each task has `id`, `subject`, `description`, `status`, `owner` and `blocked_by` (a list of task ids).

- **States.** [`STATUSES`](pattern.py#L61) are `pending`, `in_progress` and `completed`; `task_update` also accepts `deleted`, which hides the task from the list and from lookups.
- **Blocked is computed, not stored.** [`blockers`](pattern.py#L71) returns the ids in `blocked_by` whose task is neither `completed` nor `deleted`. A task with any such blocker shows as "blocked by [...]" in `task_list`. Reopening a completed task makes its dependents blocked again.
- **Adding dependencies.** `add_blocked_by` appends ids of existing tasks; it silently skips the task's own id, unknown ids and duplicates. Dependencies cannot be removed, and the code does not check for cycles.
- **Unblocking.** When a task becomes `completed`, `task_update` reports "now unblocked: [...]", listing pending tasks that depended on it and now have no blockers. Nobody is messaged or woken by this.
- **Claiming (teammates).** A teammate claims by setting `owner` to its own name, or by setting `status` to `in_progress` on an unowned task (which makes it the owner). The claim fails if the task already has an owner or still has blockers. Setting `in_progress` on a task someone else owns changes its status but not its owner. A teammate cannot set any other member as owner, and nobody can clear an owner.
- **Assigning (lead).** The lead may set the owner of any task, blocked or not, to any member including itself. Assignment does not send a message (the tool description says so).
- **Status changes.** Any member may change the status of any task, including one owned by someone else. This follows the source's note that the lead can "update the task status manually" ([SOURCE.md, section 2](SOURCE.md)).
- **Automatic completion.** When a teammate's turn ends normally, its `in_progress` tasks are marked `completed`. SOURCE.md marks this as inferred from the `TaskCompleted` hook description, not stated on the agent-teams page.

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** The baseline is one agent with the four file and Python tools. Here several agents with separate contexts work at the same time, and they need a task list, a mailbox and a team config to coordinate.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md).** Both have a lead that spawns helpers who start from the lead's prompt. There, subagents cannot talk to each other and the lead waits for each batch to return. Here teammates keep running after the lead's turn ends, claim tasks from a shared list, message each other and the lead directly, and can be woken for more turns.
- **Versus [claim_board](../claim_board/README.md).** Both use exclusive claims on shared work. claim_board has no leader: identical agents claim work with git lock files in their own clones. Here a fixed lead spawns the team and can assign tasks, claims are checked under an in-process lock, dependencies between tasks are explicit, and everyone shares one working directory.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md).** There, planners never implement, workers are isolated, and a judge decides whether to restart a cycle. Here the lead is asked, by prompt only, to wait rather than implement; workers can talk to each other; and there is no separate judge.
- **Versus [swarm_handoff](../swarm_handoff/README.md).** There, agents pass control of one shared conversation, so only one agent acts at a time. Here each teammate has its own conversation and they run concurrently.

## When it should help, and when it should not

What the source says ([primary source](https://code.claude.com/docs/en/agent-teams), quoted in [SOURCE.md](SOURCE.md)):

- Fit and cost: "Agent teams add coordination overhead and use significantly more tokens than a single session. They work best when teammates can operate independently. For sequential tasks, same-file edits, or work with many dependencies, a single session or subagents are more effective."
- Team size: "Claude decides the number of teammates to spawn based on your task"; "There's no hard limit on the number of teammates"; the best practices say "Start with 3-5 teammates" and suggest "5-6 tasks per teammate".
- Stated limits:
  - "Task status can lag: teammates sometimes fail to mark tasks as completed, which blocks dependent tasks."
  - "The lead can stop early too, deciding the team is finished before all tasks are actually complete."
  - "Sometimes the lead starts implementing tasks itself instead of waiting for teammates."
  - "Teammates may stop after encountering errors instead of recovering."
  - "Two teammates editing the same file leads to overwrites."
  - "No nested teams: teammates cannot spawn their own teammates."; "Lead is fixed"; "One team per session".
- Cost figure ([costs page](https://code.claude.com/docs/en/costs)): "Agent teams use approximately 7x more tokens than standard sessions when teammates run in plan mode". Plan mode is not implemented here, so this figure does not apply directly.

The source publishes no benchmark results.

**Analysis (ours, not from the source).** Going by the source's own guidance, this architecture should suit benchmark tasks that split into independent pieces, each touching different files, and should help least on short, sequential or single-file tasks, where spawning, briefing and messaging cost tokens without adding parallel work. In this implementation two of the stated limits are partly addressed in code: in-progress tasks are completed when a teammate's turn ends (against status lag), and the lead is woken by every batch of notifications, so it cannot end the run while a teammate is still running (unless the wake cap is reached). The run can still end with tasks unfinished if every teammate goes idle, the lead can still do the work itself, and nothing prevents two teammates writing the same file.

## How faithful this implementation is

Main deviations (full list in [SOURCE.md, section 4](SOURCE.md)):

- **Product parts omitted.** No human user talking to teammates, display modes, permission modes, plan mode and plan approval, user hooks, subagent definitions, per-teammate models, shutdown requests, session resumption, `SendMessage` summaries or `notify_when_idle`, or team cleanup.
- **Caps.** `MAX_LEAD_WAKES` and `MAX_TEAMMATE_TURNS` exist because the harness requires every loop to end; the source has no such limits.
- **In-memory state.** The task list and mailboxes are Python structures under one lock rather than files with file locking; only the team config is written, because the source says teammates read it to find members. Its path moves from `~/.claude/teams/{team-name}/config.json` to `.swarm/team/config.json`.
- **One model.** All agents use the same model and effort (harness rule); the source allows teammates to use other models.
- **Threads.** Teammates run on threads the pattern starts itself, because spawning is dynamic; all model calls still go through the harness.
- **No wake on unblocking, no notice on assignment.** The source describes neither, so neither is added.
- **Prompts.** The product's default lead and teammate system prompts are not published. `LEAD_PROMPT` and `TEAMMATE_PROMPT` paraphrase the mechanics and best practices the docs describe.
- **Run end and benchmark adapter.** The product session ends when the user ends it. Here the run ends when the team is quiet with no mail (or a cap is hit), and one extra lead turn asks for the answer in the task's format.

SOURCE.md, section 6, lists what could not be verified: mid-turn delivery "between tool calls" comes from the cross-session-messaging page, not the agent-teams page; whether an owner change notifies the new owner; the exact Task tool parameters; the automatic completion of in-progress tasks; and the product's default prompts.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| Number of teammates | Chosen by the lead, no cap | Source: the lead decides, "no hard limit"; the prompt cites "3-5" |
| Tasks per teammate | Guidance only, "5-6" in the prompt | Source best practice; not enforced |
| `MAX_LEAD_WAKES` | `12` | Our choice; the source has no limit |
| `MAX_TEAMMATE_TURNS` | `8` (first turn plus wakes, per teammate) | Our choice; the source has no limit. Once reached, the teammate stops and messages to it are refused |
| `LEAD` | `"team-lead"` | The source gives `team-lead` as the lead's agent type; using it as the name is our choice |
| `CONFIG` | `".swarm/team/config.json"` | Source path is `~/.claude/teams/{team-name}/config.json`; moved under `.swarm/` by benchmark rule |
| `STATUSES` | `pending`, `in_progress`, `completed` (plus `deleted` in `task_update`) | Source: three states; `deleted` from the tools-reference description of TaskUpdate |
| `LEAD_PROMPT`, `TEAMMATE_PROMPT` | System prompts | Paraphrased from the docs' mechanics and best practices |
| Turns per agent `send` | `40` (harness `max_turns`) | Harness |
| Model and effort | One for all agents | Harness rule |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.20; crafting 0.00; multi_doc 0.80; scheduling 0.00, 6.8× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns agent_teams --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns agent_teams --tasks logic_grid --max-cost 0.03
```

## Further reading

- [Orchestrate teams of Claude Code sessions](https://code.claude.com/docs/en/agent-teams): the architecture, task list, messaging, best practices and the limitations section.
- [Tools reference](https://code.claude.com/docs/en/tools-reference): one-line descriptions of the Task tools (`TaskCreate`, `TaskGet`, `TaskList`, `TaskUpdate`).
- [Hooks](https://code.claude.com/docs/en/hooks): `TaskCompleted` and `TeammateIdle`, including when a task is marked completed at the end of a teammate's turn.
- [Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging): how a message reaches a running session (between tool calls) or an idle one (a new turn).
- [Costs](https://code.claude.com/docs/en/costs): the token cost of agent teams.
- [`SOURCE.md`](SOURCE.md): mechanism-by-mechanism mapping, parameters, deviations and what could not be verified.
