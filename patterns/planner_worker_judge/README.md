# Planner, worker, judge

> Planners explore and create tasks but never implement, isolated workers carry out one task each in a shared workspace, and a judge decides at the end of each cycle whether a fresh cycle should start.

| | |
|---|---|
| **Built by** | Cursor (Wilson Lin, research team) |
| **Primary source** | [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents) (Jan 14, 2026) |
| **Published evidence** | case study (the FastRender web browser, plus other long runs) |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 3 to 43: per cycle 1 planner, 0 to 4 sub-planners, 0 to 8 workers and 1 judge, for up to 3 cycles, plus 1 answer agent |
| **Runs agents in parallel?** | Yes: workers run in parallel, and sub-planners started in the same turn run in parallel (harness limit of 6 at once) |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Planners, workers and a judge (Cursor), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. A cycle starts with a fresh planner that sees only the goal. It explores the directory but can never implement.
2. For a large area it spawns a sub-planner, which can spawn its own (up to depth 2). Planning is parallel and recursive.
3. Planners and sub-planners create tasks, dividing the scope so tasks overlap as little as possible. At most 8 per cycle.
4. Each task goes to its own worker. A worker sees only its task text, not the goal or the other workers.
5. Workers run in parallel and write straight into the shared directory. There is no integrator: workers resolve collisions themselves.
6. A judge inspects the directory and decides only one thing: whether to run another cycle.
7. To continue, the task list and every agent are discarded. The next cycle starts fresh; only the directory carries over. At most 3 cycles.
8. When the judge stops the loop, a read-only answer agent reads the directory and states the final answer (benchmark adapter).

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz planner_worker_judge`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

Cursor's research team wanted to run hundreds of coding agents on one project for weeks. According to [the source](https://cursor.com/blog/scaling-agents), they first let equal-status agents coordinate themselves through a shared file with locks, then through optimistic concurrency control. Neither worked: with locking, "Twenty agents would slow down to the effective throughput of two or three, with most time spent waiting", and with no hierarchy the agents "became risk-averse" and work churned ([SOURCE.md section 4 and 5](SOURCE.md)).

The design decision was to split agents into roles: "Instead of a flat structure where every agent does everything, we created a pipeline with distinct responsibilities." Planners explore the codebase and create tasks, spawning sub-planners for specific areas. Workers "don't coordinate with other workers or worry about the big picture. They just grind on their assigned task until it's done, then push their changes." At the end of each cycle "a judge agent determined whether to continue, then the next iteration would start fresh." An integrator role for quality control and conflict resolution was built and then removed, because "it created more bottlenecks than it solved. Workers were already capable of handling conflicts themselves." (all quotes from [the Cursor post](https://cursor.com/blog/scaling-agents), as recorded in [SOURCE.md](SOURCE.md)).

## Architecture

```mermaid
flowchart TD
    Goal["Task goal"] --> P["Planner<br/>read-only"]
    P -- "spawn_subplanner" --> S1["Sub-planner<br/>depth 1"]
    S1 -- "spawn_subplanner" --> S2["Sub-sub-planner<br/>depth 2"]
    P -- "create_task" --> TL["Task list<br/>this cycle only, max 8"]
    S1 -- "create_task" --> TL
    S2 -- "create_task" --> TL
    TL -- "one task text each" --> W1["Worker 1"]
    TL --> W2["Worker 2"]
    TL --> WN["Worker N"]
    W1 -- "write" --> WS["Shared working directory"]
    W2 -- "write" --> WS
    WN -- "write" --> WS
    WS -- "read" --> J["Judge<br/>no write_file"]
    J -- "continue_work true<br/>and cycle under 3" --> P
    J -- "continue_work false<br/>or cycle 3 done" --> A["Answer agent<br/>benchmark adapter"]
    WS -- "read" --> A
    A --> Out["Final answer"]
```

Only the working directory survives from one cycle to the next. The task list, the planner and sub-planner conversations, the worker notes and the judge's reason are all discarded; each new cycle builds new agents with empty contexts.

## How a run works

All steps are in [`run`](pattern.py#L53) in [pattern.py](pattern.py).

1. **Set up tools.** `read_only` is the harness's `list_files` and `read_file` ([L54](pattern.py#L54)).
2. **Start a cycle** (up to [`MAX_CYCLES`](pattern.py#L47) = 3, [L55](pattern.py#L55)). A new empty task list, a lock and a sub-planner counter are created for this cycle only ([L56](pattern.py#L56)).
3. **Plan.** A planner agent `planner-<cycle>` with the [`PLANNER`](pattern.py#L19) prompt receives only `# Goal` and the task ([L84](pattern.py#L84)). Its tools, from [`planner_tools`](pattern.py#L65), are `list_files`, `read_file`, `create_task` and, below the depth cap, `spawn_subplanner`. It has no `write_file` and no `run_python`.
   - [`create_task(description)`](pattern.py#L58) appends the text to the cycle's task list under a lock. After [`MAX_TASKS`](pattern.py#L48) = 8 tasks in the cycle (counted across all planners), further calls are refused with a message.
   - [`spawn_subplanner(area)`](pattern.py#L75) starts `subplanner-<cycle>-<n>` with the same `PLANNER` prompt, given the overall goal and its area, and returns that agent's final summary to the caller. Sub-planners have the same tools, so they can spawn further sub-planners until [`SUBPLANNER_DEPTH`](pattern.py#L50) = 2 (planner, sub-planner, sub-sub-planner). At most [`MAX_SUBPLANNERS`](pattern.py#L49) = 4 are started per cycle; extra calls are told to plan the area themselves. Several `spawn_subplanner` calls in one turn run in parallel, because the harness executes a turn's tool calls concurrently.
4. **Work.** Once the planner returns, one fresh worker `worker-<cycle>-<i>` per task is run through `ctx.parallel` ([L85-L88](pattern.py#L85)), with at most 6 at a time (harness `max_parallel`). Each worker gets the [`WORKER`](pattern.py#L29) prompt and only its task text as input, not the goal. It has all four standard tools and writes straight into the one shared directory. There is no channel between workers and no merge step. If no tasks were created, no workers run.
5. **Judge.** A judge `judge-<cycle>` with the [`JUDGE`](pattern.py#L36) prompt receives `# Goal` and the task, and has every standard tool except `write_file` ([L89-L91](pattern.py#L89)). It must reply with JSON `{reason, continue_work}`. It is not shown the task list or the worker notes.
6. **Stop or repeat.** If `continue_work` is false or missing, the loop ends ([L92-L93](pattern.py#L92)). Otherwise the next cycle starts at step 2 with new agents. After cycle 3 the loop ends whatever the judge says.
7. **Answer (benchmark adapter).** An `answer` agent with the [`ANSWER`](pattern.py#L43) prompt and read-only tools reads the directory and returns the final answer in the task's format ([L94](pattern.py#L94)). This step is not part of Cursor's design.

## A run in sequence

```mermaid
sequenceDiagram
    participant R as run
    participant P as Planner
    participant S as Sub-planners
    participant T as Task list
    participant W as Workers
    participant D as Working directory
    participant J as Judge
    participant A as Answer
    loop each cycle, at most 3
        R->>P: goal only, fresh context
        P->>D: list_files and read_file
        opt area needs its own planning
            par up to 4 per cycle, depth up to 2
                P->>S: spawn_subplanner with area
                S->>D: explore
                S->>T: create_task
                S-->>P: summary
            end
        end
        P->>T: create_task, max 8 per cycle
        P-->>R: short summary of the plan
        par one worker per task, at most 6 at once
            R->>W: one task text, no goal
            W->>D: read, write, run_python
            W-->>R: note of what changed
        end
        R->>J: goal only
        J->>D: inspect, no write_file
        J-->>R: reason and continue_work
        alt continue_work is false or missing
            R->>R: leave the loop
        else continue_work is true
            R->>R: discard task list and agents, start next cycle
        end
    end
    R->>A: task
    A->>D: list_files and read_file
    A-->>R: final answer
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Planner | The goal and the working directory | `list_files`, `read_file`, `create_task`, `spawn_subplanner` | Write files, run code, see previous cycles' plans or the judge's reason |
| Sub-planner | The overall goal, its assigned area and the working directory | Same as planner; `spawn_subplanner` only at depth 1 | Write files, run code, spawn beyond depth 2 or past 4 per cycle |
| Worker | Its own task text and the working directory | `list_files`, `read_file`, `write_file`, `run_python` | See the goal, the other tasks or other workers' notes; message anyone |
| Judge | The goal and the working directory | `list_files`, `read_file`, `run_python` | Use `write_file`; see the tasks or worker notes. Its prompt forbids changing files, but `run_python` could still write |
| Answer (adapter) | The task and the working directory | `list_files`, `read_file` | Write files, run code |

<details>
<summary>Prompt guidance, paraphrased from pattern.py</summary>

Cursor's post says "the prompts matter more" but publishes none, so every prompt here is the benchmark authors' paraphrase of the quoted descriptions ([SOURCE.md section 6](SOURCE.md)).

- **Planner** ([`PLANNER`](pattern.py#L19)): explore, create tasks with `create_task`, never implement. Workers see only one task's text, do not see the goal and do not talk to each other, so each task must stand alone. Workers share one directory, so divide the scope "so that tasks overlap as little as possible". Hand large areas to `spawn_subplanner`. Finish with a short summary.
- **Worker** ([`WORKER`](pattern.py#L29)): focus on the one task until it is done, do not coordinate, resolve collisions with other workers' changes yourself, put results in the directory because it is the only thing kept.
- **Judge** ([`JUDGE`](pattern.py#L36)): look at the directory and decide whether to continue or whether the goal is met; do not change files; a new cycle starts fresh with planners who see only the goal and the directory.
- **Answer** ([`ANSWER`](pattern.py#L43)): read the results and give the final answer in the task's exact format; do not change files.

</details>

## What makes it different

**Versus the single-agent baseline** ([`single_agent`](../single_agent/pattern.py)): one agent plans, implements and decides when to stop in one context. Here those three jobs belong to different agents, workers never see the overall goal, and context is thrown away at every cycle boundary. The source gives the reason for the fresh starts: "We still need periodic fresh starts to combat drift and tunnel vision."

**Versus the most similar architectures in this repo:**

| Architecture | Shared trait | Key difference |
|---|---|---|
| [orchestrator_workers](../orchestrator_workers/README.md) | A planning agent hands work to parallel workers | The orchestrator reads its subagents' reports and writes the answer itself. Here planners never see worker output, workers write to a shared directory, and a separate judge decides whether to go again. |
| [claim_board](../claim_board/README.md) | Many workers, one shared state, conflicts handled by the workers | Claim board is leaderless: identical agents claim work via lock files. Cursor reports trying flat self-coordination with locks first and abandoning it for this role split. |
| [agent_teams](../agent_teams/README.md) | A shared task list | Teammates claim tasks, track dependencies and message each other. Workers here receive exactly one task and have no channel to anyone. |
| [planner_generator_evaluator](../planner_generator_evaluator/README.md) | Planner, builder, and a checker that can send work round again | That evaluator scores against criteria and thresholds and sends feedback back. This judge only decides continue or stop, and nothing it says reaches the next cycle. |
| [dual_ledger](../dual_ledger/README.md) | Replanning when progress stops | Magentic-One keeps a task ledger and progress ledger across steps. Here nothing but the directory carries over. |

## When it should help, and when it should not

**What the source reports.**

- It was built for long, large coding projects: "The agents ran for close to a week, writing over 1 million lines of code across 1,000 files." Other runs are listed: a Solid to React migration ("over three weeks with +266K/-193K edits. It still needs careful review, but was passing our CI and early checks"), a Java LSP, a Windows 7 emulator and Excel ([Cursor](https://cursor.com/blog/scaling-agents)).
- Planners splitting the scope is what keeps parallel workers apart: "the harness itself is able to quite effectively split out and divide the scope and tasks such that it tries to minimize the amount of overlap of work." (Wilson Lin, quoted by [Simon Willison](https://simonwillison.net/2026/Jan/23/fastrender/)).
- Its authors' own assessment: "The system isn't perfectly efficient, but it's far more effective than we expected." and "Our current system works, but we're nowhere near optimal. Planners should wake up when their tasks complete to plan the next step. Agents occasionally run for far too long." ([Cursor](https://cursor.com/blog/scaling-agents)).
- A later Cursor post says of the browser: "It succeeded as a proof of concept, but fell far short of polished software." On a SQLite comparison with their newer harness, "the new runs sat between 73% and 85%, while the old runs ranged from 11% to 77%", and "The old run accumulated more than 70,000 conflicts before we paused it" ([Agent swarms and the new model economics](https://cursor.com/blog/agent-swarm-model-economics)). That newer harness is a different, two-role design and is not implemented here.

**What Cursor tried first and abandoned.**

- Equal-status agents coordinating through a shared file with locks: "Twenty agents would slow down to the effective throughput of two or three, with most time spent waiting."
- Then optimistic concurrency control. In both flat designs, with no hierarchy, agents "became risk-averse", and work churned.
- An integrator role for quality control and conflict resolution, removed because "it created more bottlenecks than it solved" ([Cursor](https://cursor.com/blog/scaling-agents), [SOURCE.md](SOURCE.md)).

**Analysis (ours, not the source's).** The design assumes work that a planner can split into pieces with little overlap, and a shared artifact (the codebase) that holds all progress. That suggests it suits tasks with many separable parts that each leave something in the directory. It should suit less well a task that is one tightly coupled chain of reasoning, because workers see only their own task, never the goal, and can learn about each other's work only from whatever has already been written to the directory. In this benchmark the scale is also far smaller than the one the source reports results for (at most 8 workers and 3 cycles instead of hundreds of agents over days), so the source's results should not be read as predictions for this benchmark.

## How faithful this implementation is

Main deviations; [SOURCE.md](SOURCE.md) has the full list with reasons.

- **Phased cycle, not a continuous pipeline.** Cursor's planners "continuously" create tasks while workers pick them up. Here each cycle runs plan, then work, then judge, in order. Planners do not wake up when tasks finish, which the source lists as unsolved future work.
- **Shared directory instead of git.** Workers write into one working directory instead of pushing to one branch.
- **One model, same tools.** Cursor uses "the model best suited for each role"; the benchmark uses one model for every agent. All agents use subsets of the four harness tools; browser-specific feedback loops (spec submodules, screenshot comparison, the Rust compiler) are left out.
- **Scaled down.** Hundreds to thousands of agents over days become at most 8 tasks, 4 sub-planners and 3 cycles.
- **Unknowns filled by our choices.** The source does not say what the judge sees, what it checks, how workers pick up tasks, or what carries over between cycles beyond "start fresh". The judge's tools and inputs and the worker-only-sees-its-task rule are recorded in SOURCE.md as choices or as readings of the quotes. All prompts are paraphrases.
- **Benchmark adapter.** The final `answer` agent is not in the source, whose output is the codebase itself.
- **Later swarm not mixed in.** Mechanisms from Cursor's July 2026 post (custom VCS, reconciler, review lenses, a "Field Guide" folder and others) are left out because they belong to a different two-role architecture.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| [`MAX_CYCLES`](pattern.py#L47) | 3 | Our choice. The source runs cycles until the judge stops and gives no cap. |
| [`MAX_TASKS`](pattern.py#L48) | 8 per cycle | Scaled down. The source runs "Hundreds of workers"; about 2,000 agents at peak. |
| [`MAX_SUBPLANNERS`](pattern.py#L49) | 4 per cycle | Our choice. The source gives no number. |
| [`SUBPLANNER_DEPTH`](pattern.py#L50) | 2 | Our choice. The source says only "recursive". |
| Harness `max_parallel` ([core.py](../../src/swarmbench/core.py)) | 6 | Harness setting shared by all patterns. Caps concurrent workers and concurrent tool calls. |
| Harness `max_turns` ([core.py](../../src/swarmbench/core.py)) | 40 per agent | Harness setting shared by all patterns. |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): dead_end 1.00; many_bugs 1.00; module_build 1.00, 7.0× the single agent's tokens.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): code_impl 1.00; crafting 1.00, 4.1× the single agent's tokens.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.67; crafting 0.00; multi_doc 0.40; scheduling 1.00, 6.9× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root.

Offline plumbing check, free:

```bash
uv run swarmbench run --llm fake --patterns planner_worker_judge --tasks logic_grid
```

Real model:

```bash
uv run swarmbench run --llm openai --patterns planner_worker_judge --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Wilson Lin, "Scaling long-running autonomous coding"](https://cursor.com/blog/scaling-agents) (Cursor, Jan 2026): the design implemented here, the abandoned flat designs and the integrator, the reported runs and the open problems.
- [Simon Willison, "Wilson Lin on FastRender"](https://simonwillison.net/2026/Jan/23/fastrender/) (Jan 2026): written highlights of an interview, with scale figures (about 2,000 concurrent agents at peak, nearly 30,000 commits) and the browser-specific feedback loops.
- [Wilson Lin, "Agent swarms and the new model economics"](https://cursor.com/blog/agent-swarm-model-economics) (Cursor, Jul 2026): the later two-role swarm that replaced this harness, and the SQLite comparison between the old and new designs.
- [SOURCE.md](SOURCE.md): every mechanism matched to a quote, every parameter's origin, every deviation, and what could not be verified.
