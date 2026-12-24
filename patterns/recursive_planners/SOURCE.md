# recursive_planners: sources and fidelity notes

Sources (loaded as raw HTML and converted to plain text, so every quote below is exact):
- [F] Wilson Lin (Cursor), "Towards self-driving codebases", Feb 5, 2026. https://cursor.com/blog/self-driving-codebases
- [J] Wilson Lin (Cursor), "Agent swarms and the new model economics", Jul 20, 2026. https://cursor.com/blog/agent-swarm-model-economics (used only for section 5)

## 1. Which Cursor design this is

Cursor has published three versions of its long-running coding harness:

| Version | Post | Status here |
|---|---|---|
| January 2026: planners, workers and a judge, in cycles | [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents) | built first, now in [`superseded/planner_worker_judge`](../../superseded/planner_worker_judge/README.md) |
| **February 2026: recursive planners, isolated workers, handoffs, no judge** | [F], section "The final system design" | **this pattern** |
| July 2026: a "new harness" | [J] | not built, because key parts are unpublished (section 5) |

This is the newest version published in enough detail to rebuild. [F] says of it: "No major further iterations have been necessary on the harness."

## 2. Mechanisms

All quotes are from [F].

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Root planner owns the whole scope | "A root planner owns the entire scope of the user's instructions. It's responsible for understanding the current state and delivering specific, targeted tasks that would progress toward the goal." | One `root-planner` receives the task, with `list_files` and `read_file` on its own up-to-date clone. |
| Planners do not code | "It does no coding itself." | Planners have no `write_file`, `run_python` or git tools. |
| Planners do not track workers | "It's not aware of whether its tasks are being picked up or by whom." | `create_task` returns at once with only a task number. The planner is never told when a worker starts. |
| Recursive subplanners | "When a planner feels its scope can be subdivided, it spawns subplanners that fully own the delegated narrow slice, taking full ownership in a similar way but only for that slice. This is recursive." | `spawn_subplanner(scope)` starts a planner with the same prompt and tools on its own thread. It sees only the slice it is given. |
| Workers own one task and know nothing else | "Workers pick up tasks and are solely responsible for driving them to completion. They're unaware of the larger system. They don't communicate with any other planners or workers." | One fresh worker per task, given only the task text. No messaging tool exists. |
| Own copy of the repo | "They work on their own copy of the repo" | Each worker gets a fresh git clone of a shared upstream repository. |
| One handoff to the requester | "when done, they write up a single handoff that the system submits to the planner that requested the task." | The worker's final message goes to the inbox of the planner that created the task, and to nobody else. |
| Handoff contents | "The handoff contains not just what was done, but important notes, concerns, deviations, findings, thoughts, and feedback." | Stated in the worker prompt. |
| Handoffs keep planners in motion | "The planner receives this as a follow-up message. This keeps the system in continuous motion: even if a planner is "done," it continues to receive updates, pulls in the latest repo, and can continue to plan and make subsequent decisions." | Each handoff is sent into the planner's same conversation as soon as the planner is free. Its clone is refreshed first. It may create more tasks. |
| Information goes up the chain | "All agents have this mechanism ... propagating information up the chain to owners with increasingly global views" | When a subplanner has finished, its last report is its handoff to the planner that spawned it. |
| No judge | "the judge was removed to keep the system simple." | None. |
| No integrator; workers merge | The integrator "quickly became an obvious bottleneck" and was removed. | Workers pull, resolve conflicts and push themselves (`git_pull`, `git_push`). |
| Prompt rules | "Constraints are more effective than instructions. "No TODOs, no partial implementations" works better than "remember to finish implementations."" ; "Agents were encouraged to pivot and challenge assumptions at any time." ; workers that "go outside their scope and start fixing irrelevant things" were a failure | The worker prompt says "No TODOs, no partial implementations" and to stay within the task. The planner prompt says to pivot and challenge assumptions. |

## 3. Parameters

| parameter | value | from source, or our choice |
|---|---|---|
| MAX_TASKS | 16 per run | Scaled down. [F]: "most runs would peak at several hundred agents". |
| MAX_SUBPLANNERS | 4 per run | Our choice. No number given. |
| SUBPLANNER_DEPTH | 2 | Our choice. The source says only "recursive". |
| PUSH_REMINDERS | 2 | Our choice. A worker that stops with unpushed work is told so. If it still doesn't push, its handoff says the changes are lost. |
| Workers at once | harness `max_parallel` | Harness setting shared by all patterns. |

## 4. Deviations and omissions

- **When the run ends.** The source gives no stopping rule; its runs went on for days. Here a planner has finished when it ends a turn with no tasks or subplanners outstanding, and the run ends when the root planner has finished. This follows from "it continues to receive updates": with nothing outstanding there are no more updates to come.
- **Final answer (benchmark adapter).** The source's output is the codebase. Here the root planner gets one last message asking for the answer in the task's format.
- **No concrete task range.** The source's example "Generate 20-100 tasks" is for a browser-sized project. Our prompt gives no number, because the benchmark tasks are far smaller. The cap is stated only when it is reached.
- **scratchpad.md and automatic summarising left out.** They fight drift "over long periods of time" and at context limits. Runs here are short and each planner keeps its full conversation.
- **Final "green" branch left out.** The source says a fixup pass before release "is needed" if the main branch carries errors, but does not describe it as part of the system.
- **Prompts are ours.** The source publishes no prompts, only the rules quoted above.
- **One model for every agent**, by the benchmark's rule. The source does not say which model filled which role.
- **A failed model call ends the run**, by the benchmark's rule that broken runs are never scored. The source's system tolerates individual agents failing.
- **Scale.** Hundreds of agents over a week become at most 16 workers and 4 subplanners.

## 5. Why the July 2026 version is not built

[J] reports: "The new harness outperformed the old in every mix." The comparison was a from-scratch SQLite build in Rust, against an "old swarm" whose version it does not name. So it isn't evidence against the February design specifically, or about tasks the size of a single issue.

It can't be rebuilt faithfully from what is public:
- **Review lenses:** the number used, what each sees and who acts on the findings are not given.
- **Reconciler and shared design docs:** the format and the merge procedure are not given.
- **Merge-conflict agent and megafile splitting:** triggers and inputs are not given.
- **Its own version control system:** "several of the coordination mechanisms in the next section are implemented directly inside of it", and it is private.
- **How workers report back and how a run ends** are not described.

## 6. Results the source reports

- "The system peaked at ~1,000 commits per hour across 10M tool calls over a period of one week."
- It "provides linear scaling of token throughput in a useful manner". It reports no benchmark score.
- Stated trade-off: "we accept some moments of turbulence and let the system naturally converge and settle over a short period of time."

## 7. Not verified

- The actual prompts, task format and handoff format.
- Whether planners could run commands. We gave them read-only tools because "It does no coding itself".
- What a subplanner is told about the overall goal. Ours sees only its slice, following "but only for that slice".
