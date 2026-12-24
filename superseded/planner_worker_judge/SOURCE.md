# planner_worker_judge: sources and fidelity notes (superseded)

**Superseded.** Cursor's Feb 5, 2026 post, "Towards self-driving codebases" (https://cursor.com/blog/self-driving-codebases), says "the judge was removed to keep the system simple" and describes a later final design, built in `patterns/recursive_planners`. These notes were written without that post.

Sources (all loaded as raw HTML with curl and converted to plain text, so every quote below is exact):
- [A] Wilson Lin (Cursor), "Scaling long-running autonomous coding", Jan 14, 2026. https://cursor.com/blog/scaling-agents
- [B] Wilson Lin (Cursor), "Agent swarms and the new model economics", Jul 20, 2026. https://cursor.com/blog/agent-swarm-model-economics
- [C] Simon Willison, "Wilson Lin on FastRender: a browser built by thousands of parallel agents", Jan 23, 2026. https://simonwillison.net/2026/Jan/23/fastrender/

## 1. Summary

Cursor's research team (Wilson Lin) built a harness for running hundreds of coding agents on one project for weeks, and used it to build the FastRender web browser from scratch [A][C]. After flat self-coordination (a shared file with locks, then optimistic concurrency) failed, they split agents into roles: planners explore the codebase and create tasks, and can spawn sub-planners for specific areas, recursively and in parallel. Workers each take a task, do not coordinate with each other or think about the big picture, grind until it is done, and push their changes to the same branch. At the end of each cycle a judge agent decides whether to continue, and the next iteration starts fresh. An integrator role for quality control and conflict resolution was built and then removed; workers handle conflicts themselves [A]. This pattern implements that January 2026 design. Source [B] describes a later, re-engineered swarm (two roles, planners and workers, with no judge mentioned). Its additions are listed in section 4 and are not implemented.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Role separation instead of a flat swarm | "Instead of a flat structure where every agent does everything, we created a pipeline with distinct responsibilities." [A] | Three roles with separate prompts and tools: planner/sub-planner, worker, judge. |
| Planners explore and create tasks | "Planners continuously explore the codebase and create tasks." [A] | The planner gets `list_files`, `read_file` and a `create_task(description)` tool that appends to a shared, locked task list for the cycle. |
| Planners never implement | "a planner never implements, so its context never fills with low-level detail, and a worker never plans" [B]. [A] only implies it through role separation. | Planners get no `write_file` or `run_python`. The prompt says they never implement. |
| Sub-planners, recursive and parallel | "They can spawn sub-planners for specific areas, making planning itself parallel and recursive." [A] | A `spawn_subplanner(area)` tool starts a fresh planner agent for that area. That agent has the same tools, so it can spawn further sub-planners (depth capped). Calls made in one turn run in parallel, because the harness runs a turn's tool calls concurrently. |
| Planners split work so it overlaps little | "the harness itself is able to quite effectively split out and divide the scope and tasks such that it tries to minimize the amount of overlap of work." (Wilson Lin, quoted in [C]) | Planner prompt: "divide the scope so that tasks overlap as little as possible". |
| Workers pick up tasks, no coordination, no big picture | "Workers pick up tasks and focus entirely on completing them. They don't coordinate with other workers or worry about the big picture. They just grind on their assigned task until it's done, then push their changes." [A] | One fresh worker per task, run in parallel. Each worker receives only its task text, not the overall goal, and there is no channel between workers. The prompt paraphrases the quote. |
| Changes go straight to one shared branch | "Hundreds of workers run concurrently, pushing to the same branch with minimal conflicts." [A] | Workers write directly into the single shared working directory (no forks). |
| No integrator; workers resolve conflicts | "We initially built an integrator role for quality control and conflict resolution, but found it created more bottlenecks than it solved. Workers were already capable of handling conflicts themselves." [A] | No merge or integration step. The worker prompt says that if its work collides with another worker's change, it resolves the collision itself. |
| Judge decides whether to continue; next iteration starts fresh | "At the end of each cycle, a judge agent determined whether to continue, then the next iteration would start fresh." [A] | After the workers finish, a judge returns `{reason, continue_work}`. If `continue_work` is false the loop stops. Otherwise a new cycle begins with brand-new agents. Nothing from the previous cycle is passed on except the working directory: no judge findings, no task list, no reports. |
| Fresh starts counter drift | "We still need periodic fresh starts to combat drift and tunnel vision." [A] | Every cycle builds new planner, worker and judge agents with empty contexts. |
| Final answer | none (benchmark adapter) | After the loop, an `answer` agent with read-only tools reads the directory and gives the final answer in the task's format. |

## 3. Parameters

| parameter | value used | from source, or our choice |
|---|---|---|
| MAX_CYCLES | 3 | Our choice. The source runs cycles until the judge stops ("close to a week" of running [A]) and gives no cap. A hard cap is needed so the run ends. |
| MAX_TASKS per cycle | 8 | Scaled down. The source has "Hundreds of workers run concurrently" [A], about 300 agents per machine and about 2,000 at peak [C]. Further concurrency is limited by the harness `max_parallel` (6). |
| MAX_SUBPLANNERS per cycle | 4 | Our choice. The source gives no number. |
| SUBPLANNER_DEPTH | 2 (planner -> sub-planner -> sub-sub-planner) | Our choice. The source says only "recursive". |
| Planner tools | list_files, read_file, create_task, spawn_subplanner | Read-only exploration follows "a planner never implements" [B]. Excluding `run_python` (which can write files) is our choice. |
| Worker tools | all standard tools | Our choice. Workers do the work. |
| Judge tools | list_files, read_file, run_python (no write_file) | Our choice. The source does not say what the judge inspects. |
| What the judge sees | the goal plus the working directory | Our choice. The source does not say. Worker reports are not passed, which is consistent with "start fresh" and with the repository being the shared state. |
| Worker input | only its task text | Follows "They don't ... worry about the big picture" [A]. |

## 4. Deviations and omissions

- **Benchmark adapter.** The `answer` agent at the end is not in the source. The architecture's output is the codebase itself, but the benchmark needs a final answer text.
- **Phased cycle rather than continuous pipeline.** In [A] planners "continuously" create tasks while workers pick them up. Here each cycle runs plan, then work, then judge, in sequence. The source does not describe the timing inside a cycle, and [A] lists "Planners should wake up when their tasks complete to plan the next step" as unsolved future work, so planners here do not wake up either.
- **git push mapped to writing into a shared directory.** Git, branches and commits are domain machinery. The purpose they serve (every worker's change lands in one shared state that later agents see) carries over directly to the shared workspace.
- **Domain-specific feedback loops omitted.** These are spec submodules, screenshot comparison against golden images, and the Rust compiler as a check [C]. They are specific to browser and Rust work. Workers have the generic `run_python` instead.
- **Judge tools (our choice).** The source does not say what the judge can use. It gets `list_files`, `read_file` and `run_python` but not `write_file`, so it can check work by running it. `run_python` can still write files, so "do not change any files" in its prompt is an instruction, not enforced. Planners, by contrast, lose `run_python` because the source says they never implement.
- **Model per role not reproduced.** "We now use the model best suited for each role rather than one universal model." [A] The benchmark rules require one model for all agents.
- **Scale.** Hundreds to thousands of agents, and runs lasting days to weeks, are scaled down to a few agents and at most 3 cycles.
- **Not implemented from the later swarm [B]:** custom VCS (~1,000 commits/s); planners make design decisions themselves and ensure "no two delegated subtrees decide the same question"; shared design docs with a reconciler; a "neutral third-party agent" that resolves merge conflicts; megafile flagging with an outside decomposing agent; licensed "intentional breakage" of core code; stacked "review lenses"; the agent-curated "Field Guide" folder whose index.md "is automatically injected into every agent at start". Reason: [B] describes a different, later architecture with two roles ("Our swarm has two roles"), and no judge is mentioned. Several of its mechanisms also live in its VCS and compiler. Mixing them into the January design would create a hybrid that neither post describes. Only the principle "a planner never implements ... a worker never plans" is used, because it restates the role separation of [A].
- **Abandoned designs not implemented.** These are what was tried first: equal-status agents self-coordinating via a shared file with locks, then optimistic concurrency control. With no hierarchy, agents "became risk-averse", and work churned [A]. The integrator role was also removed [A].

## 5. Results and limits the source reports

- "The agents ran for close to a week, writing over 1 million lines of code across 1,000 files." [A] https://cursor.com/blog/scaling-agents
- "Twenty agents would slow down to the effective throughput of two or three, with most time spent waiting." (the abandoned locking design) [A]
- "It took over three weeks with +266K/-193K edits. It still needs careful review, but was passing our CI and early checks." (Solid to React migration) [A]
- "A long-running agent made video rendering 25x faster with an efficient Rust version." [A]
- "Java LSP: 7.4K commits, 550K LoC", "Windows 7 emulator: 14.6K commits, 1.2M LoC", "Excel: 12K commits, 1.6M LoC" [A]
- "The system isn't perfectly efficient, but it's far more effective than we expected." [A]
- "Our current system works, but we're nowhere near optimal. Planners should wake up when their tasks complete to plan the next step. Agents occasionally run for far too long. We still need periodic fresh starts to combat drift and tunnel vision." [A]
- "At the peak, when we had the stable system running for one week continuously, there were approximately 2,000 agents running concurrently at one time. And they were making, I believe, thousands of commits per hour." (Wilson Lin in [C]) https://simonwillison.net/2026/Jan/23/fastrender/
- "The project has nearly 30,000 commits!" [C]
- "The flagship project was a long-running swarm building a web browser from scratch. It succeeded as a proof of concept, but fell far short of polished software." [B] https://cursor.com/blog/agent-swarm-model-economics
- "The browser swarm from earlier this year peaked at roughly 1,000 commits per hour on Git." [B]
- On SQLite, the old (this) harness versus the new one: "By the four-hour cutoff, the new runs sat between 73% and 85%, while the old runs ranged from 11% to 77%." "The old run accumulated more than 70,000 conflicts before we paused it" and "its single hottest file collected 7,771 conflicts, touched by 1,173 different agents." "The old run sprawled to 54 crates, including three separate SQL packages." [B]

## 6. What could not be verified

- The judge's inputs, its criteria and its exact output. [A] says only that it "determined whether to continue".
- What, if anything, carries over between cycles besides the codebase. [A] says only "start fresh".
- How workers "pick up" tasks (queue, assignment or claiming), and whether a worker takes more than one task.
- Whether planners in [A] were forbidden from writing code or running tools. Only [B] states "a planner never implements", and that is for the later swarm.
- The prompts themselves. [A] says "the prompts matter more" but publishes none, so all prompts here are our paraphrase of the quoted descriptions.
- The 47-minute video interview behind [C] was not watched. Only Simon Willison's written highlights were read.
