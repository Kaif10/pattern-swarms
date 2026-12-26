# Recursive planners

> Planners own a scope and never write code, isolated workers each do one task in their own clone, and every finished task sends a handoff back to the planner that asked for it, which can then plan again. There is no judge and no integrator.

| | |
|---|---|
| **Built by** | Cursor (Wilson Lin, research team) |
| **Primary source** | [Towards self-driving codebases](https://cursor.com/blog/self-driving-codebases) (Feb 5, 2026), section "The final system design" |
| **Published evidence** | case study (a web browser built by a week-long run); no benchmark score |
| **Implementation** | [`pattern.py`](pattern.py), with git plumbing from [`gitrepo.py`](../../src/swarmbench/gitrepo.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 1 to 21: 1 root planner, 0 to 4 subplanners and 0 to 16 workers |
| **Runs agents in parallel?** | Yes: workers and subplanners run at the same time as the planner that started them |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Recursive planners and isolated workers (Cursor), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The root planner owns the whole goal. It reads the repository but never writes code.
2. It creates a targeted task. The call returns at once, and it is not told who picks the task up.
3. It hands a narrower slice to a subplanner, which fully owns it and can split it again.
4. The subplanner creates tasks for its own slice.
5. Each worker sees only its task and works in its own clone. It merges conflicts itself and pushes. No integrator.
6. A finished worker writes one handoff. It goes only to the planner that asked, as a follow-up message.
7. The planner looks at the latest repository and can plan again. It need not wait for the other workers.
8. The subplanner gets its own workers' handoffs, then reports on its slice to the root planner.
9. No judge: the run ends when the root planner stops with nothing outstanding. It then states the answer (benchmark adapter).

</details>

The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz recursive_planners`.

## The idea

Cursor went through several designs while building a web browser with agents, and [the source](https://cursor.com/blog/self-driving-codebases) explains why each was dropped:

1. **Equal agents sharing a state file.** "20 agents would slow to the throughput of 1-3 with most time spent waiting on locks."
2. **Planner, executor, workers and a judge.** Better, but "bottlenecked by the slowest worker" and "too rigid": problems found mid-way could not change the plan until the next cycle.
3. **One continuous executor.** It planned, spawned workers and judged at once. With so many roles it would "sleep randomly, stop running agents, do work itself" and "claim premature completion".
4. **The final design, built here.** Planning and coding are fully separate, planning is recursive, and results flow back as messages.

The key piece is the **handoff**. A worker reports "not just what was done, but important notes, concerns, deviations, findings, thoughts, and feedback" to the planner that requested the task. So "even if a planner is "done," it continues to receive updates, pulls in the latest repo, and can continue to plan".

## Architecture

```mermaid
flowchart TD
    Goal["Task goal"] --> R["Root planner<br/>read-only"]
    R -- "create_task" --> W1["Worker<br/>own clone"]
    R -- "spawn_subplanner" --> S["Subplanner<br/>read-only, owns one slice"]
    S -- "create_task" --> W2["Worker<br/>own clone"]
    S -- "spawn_subplanner" --> S2["Sub-subplanner<br/>depth 2"]
    W1 -- "handoff" --> R
    W2 -- "handoff" --> S
    S2 -- "report" --> S
    S -- "report" --> R
    W1 -- "pull, merge, push" --> U["Upstream git repo"]
    W2 -- "pull, merge, push" --> U
    U -- "latest state" --> R
    U -- "latest state" --> S
    R -- "nothing outstanding" --> Out["Final answer<br/>benchmark adapter"]
```

## How a run works

1. **Seed.** The working directory is committed to a shared upstream repository. Every agent gets its own clone.
2. **Plan.** The root planner reads its clone and calls `create_task` or `spawn_subplanner`. Both return at once.
3. **Work.** Each task goes to a fresh worker that sees only the task text. It edits its clone, then pushes. A push is rejected if upstream has moved, so the worker pulls, resolves any conflict and pushes again. If it stops with unpushed work it is reminded twice; after that its handoff says the changes were lost.
4. **Hand off.** The worker's final message is delivered to the planner that created the task, as a follow-up in the same conversation. The planner's clone is updated first. Handoffs that arrive while the planner is busy are delivered together when its turn ends.
5. **Plan again, or not.** The planner may create more tasks after any handoff.
6. **Finish.** A planner has finished when it ends a turn with nothing outstanding. A subplanner's last report then goes to the planner that spawned it. When the root planner has finished, upstream becomes the graded result.
7. **Answer (benchmark adapter).** The root planner is asked for the final answer in the task's format.

If any model call fails for good, the whole run stops and isn't scored.

## A run in sequence

```mermaid
sequenceDiagram
    participant R as Root planner
    participant S as Subplanner
    participant W as Workers
    participant U as Upstream repo
    R->>U: read
    R->>W: create_task A
    R->>S: spawn_subplanner with one slice
    Note over R: turn ends, tasks outstanding
    S->>W: create_task B
    W->>U: A: push
    W-->>R: handoff A
    R->>U: read latest
    R->>W: create_task C
    W->>U: B: push rejected, pull, merge, push
    W-->>S: handoff B
    S-->>R: report on the slice
    W->>U: C: push
    W-->>R: handoff C
    Note over R: nothing outstanding
    R->>R: final answer
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Root planner | The goal, the latest repository, handoffs from its own tasks and subplanners | `list_files`, `read_file`, `create_task`, `spawn_subplanner` | Write files, run code, see which worker has a task |
| Subplanner | Only its slice, the latest repository, its own handoffs | The same; `spawn_subplanner` only at depth 1 | Write files, run code, see the overall goal |
| Worker | Only its task text and its own clone | The four standard tools, `git_pull`, `git_push` | See the goal, message anyone |

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** One agent plans, codes and decides when to stop in one context. Here the planner's context holds only code it has read and handoffs, and a worker's only its own task.
- **Versus Cursor's [January design](../../superseded/planner_worker_judge/README.md).** That one ran in cycles: plan everything, wait for all workers, let a judge decide, then start again from nothing. Here planners keep their context and react to each result as it arrives, and nobody judges.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md).** That lead waits for its batch of subagents and may do small steps itself. These planners never code, need not wait for a whole batch, and delegate planning itself.
- **Versus [claim_board](../claim_board/README.md).** Both use isolated clones and leave merging to the workers. Claim board has no planner: each agent picks its own work.
- **Versus [agent_teams](../agent_teams/README.md).** Teammates message each other and share a task list. Workers here can't communicate, and only the requester hears from them.

## When it should help, and when it should not

**What the source reports.** The system was built for very large projects: it "peaked at ~1,000 commits per hour across 10M tool calls over a period of one week". It accepts some errors in exchange for speed. No benchmark score is given.

**Analysis (ours, not the source's).** It should suit work with many separable parts. On a small, tightly coupled fix there is little to split, and the planner must describe the problem fully to a worker that can't see the goal, so detail can be lost. The scale here is far below the one it was designed for, so the source's results don't predict results here.

## How faithful this implementation is

Main deviations; [SOURCE.md](SOURCE.md) has the full list with reasons.

- **Stopping rule.** The source gives none. Here a planner has finished when it stops with nothing outstanding.
- **Scaled down** from hundreds of agents to at most 16 workers and 4 subplanners.
- **Prompts are ours**, built from the source's published rules. Cursor publishes no prompts.
- **Left out:** `scratchpad.md`, automatic summarising (both for runs lasting days) and the final "green" fixup branch, which the source suggests but doesn't describe.
- **One model for every agent**, by the benchmark's rule.
- **Not Cursor's newest harness.** A July 2026 post describes a later one, but leaves out too much to rebuild. [SOURCE.md](SOURCE.md#5-why-the-july-2026-version-is-not-built) lists what is missing.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `MAX_TASKS` | 16 per run | Scaled down; the source peaked at several hundred agents |
| `MAX_SUBPLANNERS` | 4 per run | Our choice; no number given |
| `SUBPLANNER_DEPTH` | 2 | Our choice; the source says only "recursive" |
| `PUSH_REMINDERS` | 2 | Our choice |
| Harness `max_parallel` ([core.py](../../src/swarmbench/core.py)) | 6 by default, 2 on SWE-bench | Harness setting shared by all patterns; caps workers running at once |

## Results in this benchmark

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): swebench_verified 0.80. Mixed line endings in our Windows setup made merges harder in two of its 20 runs (see RESULTS).
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): not run.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root. Offline plumbing check, free:

```bash
uv run swarmbench run --llm fake --patterns recursive_planners --tasks logic_grid
```

Real model:

```bash
uv run swarmbench run --llm openai --patterns recursive_planners --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Wilson Lin, "Towards self-driving codebases"](https://cursor.com/blog/self-driving-codebases) (Cursor, Feb 2026): the design built here and the ones it replaced.
- [Wilson Lin, "Scaling long-running autonomous coding"](https://cursor.com/blog/scaling-agents) (Cursor, Jan 2026): the earlier design with a judge.
- [Wilson Lin, "Agent swarms and the new model economics"](https://cursor.com/blog/agent-swarm-model-economics) (Cursor, Jul 2026): the later harness.
