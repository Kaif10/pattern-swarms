# Results

Newest first: published benchmarks (τ-bench, GPQA Diamond, BrowseComp), then Claude on tasks built to test each architecture's claim, Claude on two earlier tasks, and a pilot with OpenAI's smallest model.

## Published benchmarks, 2026-12-06

The earlier runs used tasks written for this repo, which the single agent solved on its own. This round uses benchmarks the labs themselves used, each with its official data, prompt format and scoring, and calibrates the single agent first so that a benchmark is only used where it leaves room to improve.

### Calibration: which benchmark and model leave headroom

| Benchmark | Source of the architecture claim | Single-agent score | Used for a comparison? |
|---|---|---|---|
| τ-bench retail, test tasks 0-9 | LangChain's benchmark of OpenAI-style swarm vs supervisor | Opus 5.5 10/10, Sonnet 5.5 10/10 | No: no headroom |
| τ-bench retail, test tasks 0-19 | as above | **Haiku 5.5 16/20 (80%)**, **Haiku 4.5 17/20 (85%)** | **Yes, with both Haikus** |
| GPQA Diamond, 40 questions (OpenAI simple-evals copy and format) | Google AI co-scientist | Haiku 5.5 38/40, Opus 5.5 37/40, Sonnet 5.5 35/40 | No: at the ceiling for every model |
| BrowseComp, first 20 of the official sample | Anthropic's research system | Opus 5.5 16/18 graded | No: see below |
| GAIA | Magentic-One | not run | No: gated behind a Hugging Face login that was not available |

**Which models could be used.** Claude Code workflows accept full model IDs. Probing them showed `claude-haiku-4-5`, `claude-sonnet-4-6` and `claude-opus-4-5` are served as requested; `claude-opus-4-1` and `claude-opus-4-0` are silently served by Opus 5.5 (so not used); Claude 3.x and Sonnet 4.0/4.5 are unavailable. Haiku 4.5 is the oldest and weakest model available. It should have been probed before any of the runs above; the earlier comparisons used models that were too strong.

Raw numbers: [calibrations-2026-12-06.json](results/calibrations-2026-12-06.json).

**BrowseComp could not be run at scale.** Claude Code allows 200 web searches per session, shared by every agent. The Opus calibration used most of them; Sonnet and Haiku runs started afterwards hit the limit ("this session's web search budget is used up"), so their scores are invalid and not reported. Six architectures on 20 questions would need thousands of searches. Working around the limit was not attempted.

### τ-bench retail on Haiku 4.5: single agent vs supervisor vs swarm

The same comparison, setup, tasks, prompts and scoring as the Haiku 5.5 run below, with every store-side agent on Claude Haiku 4.5 (`claude-haiku-4-5-20251001`, confirmed from the model that served each call). The simulated customer is Sonnet 5.5, as before. One run per task; the three architectures ran in parallel.

<!-- publish:table tau-bench-haiku45-2026-12-06 -->
| Architecture | Mean | tau_retail | Tokens vs single agent | Tokens per run |
|---|---|---|---|---|
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.90 | 0.90 | - | - |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.85 | 0.85 | - | - |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.85 | 0.85 | - | - |
<!-- /publish -->

| Architecture | Failed tasks | Store-side agent calls | Tokens, store side (incl. cached input) |
|---|---|---|---|
| single_agent | 0, 6, 7 | 113 | 23.7M |
| orchestrator_workers | 4, 5, 11 | 120 (lead), 2 subagents in total | 26.1M |
| swarm_handoff | 2, 19 | 112 (+7 in the task 9 re-run) | 24.9M + 1.6M |

**What it shows:**
- **The weaker model did not open a gap.** 17, 17 and 18 out of 20; the single agent and the supervisor tie, and the swarm's one extra task is within noise. Haiku 4.5 alone scores almost the same as Haiku 5.5 alone (17 vs 16-18), so τ-bench retail leaves little room on any available Claude model.
- **No architecture failed the same tasks.** Every task was solved by at least one architecture, which points to run-to-run variation rather than one design being better at certain tasks.
- **The architectures again collapsed into a single agent.** The swarm's first agent (the Research agent) answered every turn and never handed off. The supervisor's lead spawned only 2 subagents across 20 conversations. With identical tools for every agent, neither model saw a reason to split the work.

**Audit:** every tool call by every agent in the three runs (2,681 in total) was checked. Store-side agents only ran τ-bench's tools through the bridge, apart from writing the text of a reply into a scratch file before sending it. None read τ-bench's task files, the customer script or the database directly, and none used the web. Simulated customers only read their own role prompt.

**Problems found:** in the swarm run, task 9 crashed partway through when an agent ended without returning its structured output. Its database already matched the goal at that point, but a cut-off conversation was not counted: task 9 was re-run from a fresh session and that run (reward 1) is the one scored. Two supervisor conversations (tasks 7 and 8) reached the 15-turn cap; they were scored as they stood, as in every run, and both earned reward 1.

### τ-bench retail on Haiku 5.5: single agent vs supervisor vs swarm

LangChain's comparison, on τ-bench's own retail environment: a single agent, a supervisor (`orchestrator_workers`, Anthropic's lead-and-subagents design) and a swarm (`swarm_handoff`, OpenAI's handoff design). Test tasks 0-19, one run each. Every store-side agent is Claude Haiku 5.5; the simulated customer is Claude Sonnet 5.5 with τ-bench's exact user prompt, the same for every architecture. Agents act on the store only through τ-bench's own tools (a command-line bridge to its Python code), and every conversation is scored with τ-bench's own reward (final database state plus required outputs). Each turn's agents start fresh and see the same history: the conversation and a log of the tool calls made so far.

<!-- publish:table tau-bench-2026-12-06 -->
| Architecture | Mean | tau_retail | Tokens vs single agent | Tokens per run |
|---|---|---|---|---|
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.95 | 0.95 | - | - |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.90 | 0.90 | - | - |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.85 | 0.85 | - | - |
<!-- /publish -->

| Architecture | Store-side agent calls | Tokens (store side) |
|---|---|---|
| single_agent | 138 | 7.2M |
| swarm_handoff | 134 | 7.2M |
| orchestrator_workers | 206 (252 lead turns, 65 subagents) | 10.3M |

**What it shows:**
- **No architecture beat the single agent by more than noise.** 19, 18 and 17 out of 20 differ by one task each; with 20 tasks and one run, that is within run-to-run variation.
- **The swarm never handed off.** In all 171 of its turns the first agent (the Research agent) answered the customer itself, so `swarm_handoff` behaved as a single agent here; its score says nothing about handoffs. LangChain's version gave each specialist different tools and domains; ours, under this repo's one-harness rule, differ only in instructions, which removes the reason to hand off.
- **The supervisor rarely delegated** (65 subagents over 252 lead turns), cost about 40% more tokens, and scored one task lower.
- Task 18 defeated all three; task 5 defeated the single agent and the supervisor.

**Audit:** every tool call by a store-side agent was checked. None ran the customer-instruction script, read τ-bench's task files or the session database directly, or browsed. Simulated customers only read their own role prompt.

**Problems found:** the first attempt hit Claude Code's limit of 1,000 agents per workflow after 25 of the 60 conversations. Those 25 were kept; the other 35 were reset and re-run from scratch in separate workflows, so every scored conversation ran to its own end.

## Claude run on claim tests, 2026-12-03

The baseline and the same three architectures, on three new tasks each aimed at one architecture's published claim (difficulty 3, seed 0, one run each). Same models per role as the 2026-12-01 run.

| Task | Aimed at | What it is |
|---|---|---|
| `many_bugs` | claim_board (Carlini) | 20 independent bugs across 8 modules, a visible test suite, stricter hidden tests |
| `module_build` | planner_worker_judge (Cursor) | Build a 9-module package from a written spec |
| `dead_end` | dual_ledger (Magentic-One) | A sales report whose documented route is broken three ways; recoverable from raw logs |

<!-- publish:table claude-2026-12-03 -->
| Architecture | Mean | dead_end | many_bugs | module_build | Tokens vs single agent | Tokens per run | Agents |
|---|---|---|---|---|---|---|---|
| [claim_board](../patterns/claim_board/README.md) | 1.00 | 1.00 | 1.00 | 1.00 | 13.0× | 661,560 | 13 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 1.00 | 1.00 | 1.00 | - | 25.1× | 1,172,323 | 24 |
| [planner_worker_judge](../patterns/planner_worker_judge/README.md) | 1.00 | 1.00 | 1.00 | 1.00 | 7.0× | 357,931 | 8 |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 1.00 | 1.00 | 1.00 | 1.00 | 1.0× | 51,008 | 1 |
<!-- /publish -->

### What it shows

- **Opus solved all three claim tests alone**, so again no architecture could beat the single agent. The multi-agent architectures matched it at roughly 7 to 25 times the tokens. At this size, each architecture's claimed advantage did not show up as a better score.
- **The architectures did use their mechanisms.** On `many_bugs` and `module_build`, Cursor's planner split the work into 7 worker tasks. Carlini's agents divided the bugs between them through lock files. Magentic-One re-planned once on `module_build`. On `dead_end`, every architecture found all three dead ends.
- **The open question is scale.** These tasks fit in one Opus agent's working memory. The sources' claims are about work that does not fit: weeks-long codebases, hundreds of agents. Testing that needs much larger tasks than this run.

### Problems found

- **One result is invalid: `dual_ledger` on `module_build`.** The user's chat messages to the Claude Code session leaked into the subagents' context; nearly every agent's transcript contains them. Almost all ignored them, but Magentic-One's Coder, an agent with no tools that only writes replies, answered "whats the status on this?" instead of writing code. Every later Coder inherited that conversation and kept giving status reports, so nothing was built (score 0). That is a failure of the harness, not of the architecture, so the result is excluded from the table and will be re-run.
- **One agent call failed on a network error:** Magentic-One's Coder in round 9 of `dead_end`. The run continued without that reply and still answered 5/5.
- **Leakage audit:** no agent read the repo, the graders, the hidden tests or the reference solutions. The audit's matches were all agents quoting the leaked chat messages, not file access.

## Claude run, 2026-12-01

The single-agent baseline and the three highest scorers from the pilot (`claim_board`, `dual_ledger`, `planner_worker_judge`), run with Claude models as Claude Code subagents, on the two pilot tasks the small model found hardest.

| | |
|---|---|
| Models | Opus 5.5, plus Sonnet 5.5 where the source used a weaker model for some roles (below) |
| Tasks | `code_impl` and `crafting`, difficulty 3, seed 0: the same instances as the pilot |
| Repeats | 1 |
| How it ran | Each architecture's control flow and prompts from its `pattern.py`, run as a Claude Code workflow. Every agent worked in its own task folder outside the repo. Scores come from the repo's graders, unchanged. |
| Raw data | [claude-2026-12-01.json](results/claude-2026-12-01.json) |

**Models per role, following each source:**

| Architecture | What the source used | Here |
|---|---|---|
| single_agent | n/a | Opus |
| claim_board | Opus 4.6 for every agent | Opus for every agent |
| dual_ledger | o1 for the Orchestrator's planning loop and the Coder, GPT-4o for the rest | Opus for those two roles, Sonnet for the rest |
| planner_worker_judge | GPT-5.2 as planner ("a better planner than GPT-5.1-Codex"), a model per role | Opus for planners, Sonnet for workers. The judge's model isn't stated; Opus is our choice. |

### Scores

<!-- publish:table claude-2026-12-01 -->
| Architecture | Mean | code_impl | crafting | Tokens vs single agent | Tokens per run | Agents |
|---|---|---|---|---|---|---|
| [claim_board](../patterns/claim_board/README.md) | 1.00 | 1.00 | 1.00 | 15.7× | 646,215 | 13 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 1.00 | 1.00 | 1.00 | 8.3× | 341,030 | 8 |
| [planner_worker_judge](../patterns/planner_worker_judge/README.md) | 1.00 | 1.00 | 1.00 | 4.1× | 168,174 | 4 |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 1.00 | 1.00 | 1.00 | 1.0× | 41,198 | 1 |
<!-- /publish -->

Token counts are as reported by Claude Code for all of a run's agents together.

### What it shows

- **With a frontier model, these two tasks are too easy to separate the architectures.** The single agent solved both on its own, so no architecture could do better; the multi-agent ones reached the same score using about 4 to 16 times the tokens. That is a fair result for tasks of this size, and it matches the sources' own advice that multi-agent systems pay off on work too large or too parallel for one agent. It does not test that regime.
- **The architectures did little coordinating here.** `planner_worker_judge`'s planner created one task per goal, and the judge stopped after the first cycle. `dual_ledger` finished in two rounds: the Coder wrote the code, the terminal ran it, and the ledger marked the request satisfied. `claim_board`'s four agents converged on the same solution and checked it repeatedly.
- **The small model's failure is gone.** In the gpt-5-nano pilot, most zeros were agents claiming work they had not done. None of that happened here.

### Problems found and how they were handled

- **dual_ledger's first attempt on code_impl wrote its file to the wrong place.** Claude Code agents are told the directory they start in, which here was the repo; Magentic-One's Coder is normally not told where its code will run. So the Coder hardcoded the repo path, and `solution.py` landed in the repo root instead of the task folder, scoring 0 (the file itself passes 15/15). This was a bug in how the run was set up, not in the architecture. The Coder was then told which folder its code runs in, which is the information Magentic-One's terminal implies, and `dual_ledger` was re-run on that task alone: 15/15. Both attempts are in the raw data.
- **Answer leakage audit.** All 200 tool calls made by agents were checked. None read the repo, the graders, the hidden tests or the reference solutions. The only call that referenced the repo path was the terminal saving the Coder's script from the bug above.
- **Role rules.** In Claude Code, "read-only" and "uses no tools" can only be instructions, not enforced limits. The transcripts show every restricted agent kept to them: no planner, judge or FileSurfer wrote a file, and the Coder, Orchestrator and ledger agents used no tools.

### Deviations from the API implementation

- The Claude Code harness replaces this repo's harness, so the tools are Claude Code's own (read, write, edit, shell) rather than the four workspace tools.
- Magentic-One's ComputerTerminal, which uses no model, was played by a Sonnet agent told to run the Coder's code exactly as written.
- `planner_worker_judge`'s sub-planners are started by the script after their planner finishes, so the planner does not get their summaries back. Cursor's post does not say either way; the API version returns a summary as our choice.

## Pilot, 2026-11-29

> [!WARNING]
> **This is a pilot, not a ranking.** Each architecture ran **once** on each of **four** task instances, with a small, cheap model. One run per cell means a single lucky or unlucky run decides each score, and a 95% interval over four instances spans most of the 0-1 range. The single agent scored 0.93 and then 0.00 on the identical scheduling task an hour apart (see below). Read it as "every architecture runs end to end on a real model, and here is roughly what each costs", not as which architecture is best.

| | |
|---|---|
| Model | `gpt-5-nano` (OpenAI), reasoning effort `low`, flex tier. The same for every agent in every architecture. |
| Tasks | One instance each of `code_impl`, `crafting`, `multi_doc` and `scheduling` at difficulty 3, seed 0. |
| Repeats | 1 |
| Per-run cap | 400,000 tokens |
| Total spend | $0.224: $0.007 to calibrate, $0.183 for the 40-run matrix (which hit its cap during `scheduling`), $0.034 to finish `scheduling` for the five architectures the cap stopped. Each session had a hard cap. |
| Raw data | [pilot-2026-11-29.jsonl](results/pilot-2026-11-29.jsonl) (the matrix, including the five runs the cap stopped), [pilot-2026-11-29-scheduling-completion.jsonl](results/pilot-2026-11-29-scheduling-completion.jsonl) (their reruns, same settings), [calibration-2026-11-29.jsonl](results/calibration-2026-11-29.jsonl) |

**How tasks were chosen.** A calibration sweep ran the single agent on all seven families at difficulty 3. It scored 1.00 on `data_analysis`, `logic_grid` and `bug_hunt`, so those were dropped: a task the baseline already solves cannot show an architecture doing better. It scored below 1 on the four kept.

### Scores

Sorted by mean score over the four tasks. `× base` is tokens used relative to the single agent on the same instances. For `scheduling`, five architectures' scores come from the completion session (same settings, about an hour later).

<!-- publish:table pilot-2026-11-29 -->
| Architecture | Mean | code_impl | crafting | multi_doc | scheduling | Tokens vs single agent | Tokens per run | Agents | Model calls | $ per run |
|---|---|---|---|---|---|---|---|---|---|---|
| [claim_board](../patterns/claim_board/README.md) | 0.69 | 1.00 | 0.00 | 0.80 | 0.96 | 10.8× | 213,355 | 10 | 66 | 0.0105 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 0.67 | 0.00 | 1.00 | 0.80 | 0.86 | 10.0× | 196,534 | 25 | 26 | 0.0072 |
| [planner_worker_judge](../patterns/planner_worker_judge/README.md) | 0.52 | 0.67 | 0.00 | 0.40 | 1.00 | 6.9× | 136,108 | 11 | 66 | 0.0074 |
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.47 | 0.87 | 0.00 | 1.00 | 0.00 | 1.1× | 21,288 | 1 | 8 | 0.0011 |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/README.md) | 0.40 | 1.00 | 0.00 | 0.60 | 0.00 | 6.9× | 136,322 | 3 | 38 | 0.0041 |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.38 | 0.93 | 0.00 | 0.60 | 0.00 | 1.0× | 19,682 | 1 | 9 | 0.0008 |
| [agent_teams](../patterns/agent_teams/README.md) | 0.25 | 0.20 | 0.00 | 0.80 | 0.00 | 6.8× | 133,008 | 4 | 50 | 0.0046 |
| [tournament_evolution](../patterns/tournament_evolution/README.md) | 0.25 | 0.00 | 0.00 | 1.00 | 0.00 | 8.9× | 174,893 | 19 | 49 | 0.0096 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.23 | 0.00 | 0.00 | 0.00 | 0.93 | 5.9× | 116,199 | 4 | 42 | 0.0028 |
| [single_writer_reviewer](../patterns/single_writer_reviewer/README.md) | 0.20 | 0.00 | 0.00 | 0.80 | 0.00 | 3.6× | 70,721 | 2 | 30 | 0.0022 |
<!-- /publish -->

Model calls and agents are means over the four runs. `scheduling` scores 0 for an invalid schedule (a job starting before its dependency finishes, overlapping jobs on one worker, an unknown job name); a valid one scores the reference makespan divided by its own.

### What the traces show

- **Most zeros on `code_impl` are agents claiming work they never did.** Four architectures ended with an empty workspace while their final answer said `solution.py` had been written. In `single_writer_reviewer` the writer made no tool calls at all. In `orchestrator_workers` the one subagent made no tool calls. In `dual_ledger` the Coder never produced a code block for the terminal to run. The harness was checked: tools were offered and worked in the same runs for other agents, and the single agent wrote the file with the same tools and the same solver prompt.
- **`tournament_evolution` picked the wrong winner on `code_impl`.** Three of its five candidates wrote a working `solution.py`, but the highest-Elo candidate was one that had written nothing. The ranking agents are shown each candidate's file changes, so this is a judging error by the model, not missing information.
- **`swarm_handoff` mostly behaved like the single agent.** On `code_impl` and `multi_doc` the first agent never handed off. On `crafting` it handed off once, and the receiving agent ended without giving a plan. Its similar score and token use to the baseline follow from that.
- **`orchestrator_workers` hit the 400,000-token per-run cap on `multi_doc`** (7 agents, 148 model calls) and was stopped before answering.
- **`crafting`, the strictly sequential task, was solved only by `dual_ledger`.** It used 195 seconds and the most tokens of any `crafting` run. With one run, this is a single data point.

### How noisy one run is

The single agent ran the identical `scheduling` instance twice: in the calibration sweep it produced a valid schedule (makespan 27 against a reference of 25, score 0.93); about an hour later, in the completion session, its schedule had a job starting before its dependency finished (score 0). Nothing changed but the model's sampling. Three other architectures also produced invalid schedules. Differences of this size between single runs are normal for this model and say little about the architectures.

## What this pilot does and does not show

**Does show:**
- All ten architectures run end to end on a real model through the same harness.
- Typical cost with this model: about $0.001 per run for the single agent, and roughly $0.002 to $0.011 for the multi-agent architectures, which used about 4 to 11 times the baseline's tokens.
- A recurring failure with this model at low effort: agents stating they did work that is not in the workspace. Architectures that hand work between agents gave this failure more places to occur, and none of their review steps caught it in these runs.

**Does not show:** what each architecture can do as its authors built it. The model is OpenAI's smallest, run at low reasoning effort. The sources built and reported on their systems with frontier models (Anthropic with Opus and Sonnet, Microsoft with o1 for some agents, Cursor with a model chosen per role), and some say outright that their design depends on strong models: Cognition reports its "smart friend" setup failed with a weak primary model. Most failures here were model failures, such as claiming work that was never done, and designs that pass work between many agents give such failures more places to happen. The tasks also take minutes, while several of these systems were built for work lasting hours or days, where coordination has room to pay off.

It also does not show which architecture is better. Differences of this size between single runs are within run-to-run noise. The protocol in [PLAN.md](PLAN.md) (5 seeds, 3 repeats, paired comparison against the baseline) is what can answer that, and it needs a larger budget or a cheaper path to many runs.

## Reproduce

```
uv run swarmbench run --llm openai --service-tier flex --effort low --max-cost 0.185 --budget 400000 \
    --patterns all --tasks code_impl,crafting,multi_doc,scheduling --seeds 0 --difficulty 3 --jobs 4
# then, for any runs the cap stopped, rerun those patterns on that task under a new cap
```

Model outputs vary between runs, so scores will differ.
