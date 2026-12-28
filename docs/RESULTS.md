# Results

Does a published multi-agent architecture beat one agent with the same model and tools? This page compares each of the repo's nine architectures with a single-agent baseline on at least one public benchmark, using the benchmark's official data and scorer. Magentic-One and Google's co-scientist were tested on benchmarks their own authors used; for the others the benchmark is this repo's choice. No design shows a statistically reliable gain over one agent at these sample sizes once answer formats are equalised. Several designs were built for multi-day projects that are out of reach here.

## Invalid and being rerun (found 2026-12-28)

An independent check of the raw logs found faults in this repo's setup, not in the designs:

- **`planner_generator_evaluator` on SWE-bench (15/20): do not rely on it.** Agents that called a tool directly were told it didn't exist. The evaluator mostly concluded it had no tools and failed work it had never opened, so this run doesn't test the design.
- **`agent_teams` on SWE-bench (14/20): do not rely on it.** Two edits to one file made in the same reply could overwrite each other. This removed an import from its fix for sphinx-9711, which then failed. Every SWE-bench log was checked, and it happened only once. The tool fault above also hit some of its teammates.
- **`orchestrator_workers` on BrowseComp (17/50) and AssistantBench: do not rely on them.** The lead could also start Claude Code's built-in helpers, which don't have Anthropic's subagent prompt, and often did. On BrowseComp, four runs whose subagents were cut off were scored as wrong. The Sonnet and Haiku mix had the same helper problem (16 of 105 subagents) and is not being rerun.
- **The other SWE-bench setups had the same tool fault.** Most of their agents recovered, so it mainly raised their costs. The single agent is being rerun too, so that the comparison is fair.
- **`dual_ledger` on AssistantBench:** one of the 33 questions was scored on a connection error and is being rerun.

## Why the results came out this way

Read from the run logs after scoring. The logs are in [`evidence/`](../evidence/README.md), with a script that recounts the main claims. These explain individual tasks; they are not statistical evidence, and the samples are too small to generalise from.

| Design | Result | What the logs show |
|---|---|---|
| OpenAI's customer-service swarm (τ-bench) | 14/20 vs 18/20 | All three setups failed tasks 5 and 19. The swarm alone also failed four. **3:** the triage agent can't look anything up, so the customer never got the T-shirt count they asked for. **13 and 14:** the customer went to the account agent, which can't do returns; it sent them to a human instead of back to triage. That agent is this repo's addition to OpenAI's example. **18:** the return was done, but the customer wavered and was sent to a human. |
| OpenAI's research swarm (web) | 19/50 vs 15/50; 0.37 vs 0.33 | It never handed off in 83 questions: the first agent already had web search and could finish alone. One agent given the same prompt scored 0.38 on AssistantBench, so the edge there is the prompt, not teamwork. |
| Anthropic's research system (τ-bench) | 18/20 vs 18/20 | The lead started only 1 subagent in 20 conversations, so it worked almost entirely as one agent. |
| Cursor's recursive planners (SWE-bench) | 16/20 vs 14/20 | Its one loss to the single agent, django-13821, came from two clashing orders: one worker updated the SQLite version check to 3.9.0, another was told to remove checks for versions below 3.9.0, and the deletion won the merge. |
| Cognition's writer + reviewer (SWE-bench) | 16/20 vs 14/20 | One of its two extra fixes was the reviewer's: on matplotlib-22865 it caught a fix that was too broad. On sympy-24066 the writer already had the final fix before the review. All five teams fixed sympy-24066, so that one was a miss by the single agent. |
| Google's co-scientist (GPQA) | 18/20 vs 14/20 | On all 5 questions it won, its first call had already named the answer. That is a [fault in our build](#gpqa-diamond-googles-ai-co-scientist-2026-12-23), fixed since but not rerun. |
| Sonnet lead with Haiku subagents (BrowseComp) | 12/20 vs 17/20 | About three quarters of the money ($55 of $74) went to the Haiku subagents, so the weaker model did most of the searching. Likely cause, not tested separately. |
| Magentic-One (BrowseComp) | 11/20 vs 7/20 | On the 4 questions it won, the single agent gave up once and settled on the wrong person three times. Magentic-One's ledger of confirmed and open facts may be why it kept looking. Not tested separately. |

**No explanation yet:** why Anthropic's research system kept most of its AssistantBench lead after answer formats were equalised, and the one- and two-task differences of the other SWE-bench designs.

## SWE-bench Verified: the five coding designs, 2026-12-26

### Setup

- **Why this benchmark:** the authors of these five designs published case studies or guidance, not benchmark scores. SWE-bench Verified (fix a real GitHub issue, checked by the project's own tests) is the closest standard public test of coding agents.
- **Tasks:** 20 of the 500, sampled with `random.Random(0)`, the same for every setup. One run each.
- **Agents:** each design's own `pattern.py`, unchanged, on the repo's harness ([`swe_run.py`](../benchmarks/swebench/swe_run.py)), every agent Haiku 4.5. Agents see the issue and the project's main package. The tests are not included, and the project's dependencies are not installed, so agents can't run the project's tests.
- **Scoring:** the official `swebench` 5.0.2 harness in Docker. The benchmark's own fix was scored first in the same environment and passed on all 20 tasks.
- **Evidence:** every patch and its official report is in [`evidence/swebench`](../evidence/swebench/README.md).

### Results

<!-- publish:table grid-swebench-haiku45-2026-12-26 -->
| Architecture | swebench_verified |
|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.70 |
| [single_writer_reviewer](../patterns/single_writer_reviewer/README.md) | 0.80 |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/README.md) | 0.75 |
| [agent_teams](../patterns/agent_teams/README.md) | 0.70 |
| [recursive_planners](../patterns/recursive_planners/README.md) | 0.80 |
| [claim_board](../patterns/claim_board/README.md) | 0.80 |
<!-- /publish -->

| Setup | Fixed | 95% CI | Fixed that the single agent missed / missed that it fixed | p | Holm p | Cost per task | Cost per fix |
|---|---|---|---|---|---|---|---|
| single_agent | 14/20 | 0.50–0.90 | — | — | — | $1.90 | $2.72 |
| single_writer_reviewer | 16/20 | 0.60–0.95 | 2 / 0 | 0.499 | 1.000 | $1.90 | $2.38 |
| planner_generator_evaluator | 15/20 | 0.55–0.90 | 1 / 0 | 1.000 | 1.000 | $2.53 | $3.37 |
| agent_teams | 14/20 | 0.50–0.90 | 2 / 2 | 1.000 | 1.000 | $2.10 | $3.00 |
| recursive_planners | 16/20 | 0.60–0.95 | 3 / 1 | 0.625 | 1.000 | $3.47 | $4.33 |
| claim_board | 16/20 | 0.60–0.95 | 2 / 0 | 0.499 | 1.000 | $14.34 | $17.92 |

### What it shows

- **No design is reliably better or worse than one agent here.** Eleven tasks were fixed by all six setups and three by none.
- **The teams did work as teams.** Agent teams created 48 teammates over the 20 tasks and used more than one agent on 19. Recursive planners delegated on all 20 (54 tasks handed out). The claim board ran 13 agent sessions on a typical task.
- **Extra agents don't have to cost more.** Writer + reviewer cost the same as the single agent; the claim board cost about 7.5 times as much.

### Limitations

- **Small sample, little headroom.** With 20 tasks the smallest reliably detectable difference is about 0.41, and the single agent leaves only 0.30 above it, so even a perfect score would be hard to separate from chance.
- **Short tasks.** A bug one agent fixes in a few minutes leaves little to share out. These results don't speak to the long projects several designs were built for.
- **Line endings, fixed and rerun.** The task files were first copied with Windows (CRLF) line endings while the harness writes LF, which caused or enlarged merge conflicts in designs that merge through git. Replaying every merge in all 40 `recursive_planners` and `claim_board` runs found five affected: `recursive_planners` on django-13821, sympy-13372 and sympy-19495, and `claim_board` on astropy-8707 and sphinx-9711. The runner now gives agents LF files (tested in `tests/test_swe_run.py`), and all five were discarded, rerun from scratch and rescored. Every outcome was the same as before. On django-13821 the design failed both times; in the rerun, the team removed the SQLite version check instead of raising it.
- **Reruns.** On matplotlib-22865, three setups (single agent, writer + reviewer, planner-generator-evaluator) first had access to a newer matplotlib installed on the machine. Those runs were discarded and repeated from scratch without it.
- **Contamination:** every run was scanned. No agent opened the benchmark's answers or another task's files.

## BrowseComp with Anthropic's published model mix, 2026-12-23

### Setup

- **Question:** Anthropic's research system used a stronger lead than its subagents: "a multi-agent system with Claude Opus 4 as the lead agent and Claude Sonnet 4 subagents outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval" ([SOURCE.md](../patterns/orchestrator_workers/SOURCE.md)). The main grid gives every agent Haiku 4.5. This run copies the published shape, a stronger lead with weaker subagents, and compares it, as Anthropic did, with a single agent on the lead's model.
- **Models:** Sonnet 4.6 lead with Haiku 4.5 subagents, against a single Sonnet 4.6 agent. Opus 4 and Sonnet 4 are no longer served, and Sonnet 4.6 over Haiku 4.5 keeps the same stronger-over-weaker relationship. The served models were checked in every session.
- **Questions:** the first 20 of the 50-question BrowseComp sample, the same 20 as Magentic-One's run. Same prompts, tools (web search and fetch) and Sonnet 4.6 judge as the main grid ([`bc_run.py`](../benchmarks/browsecomp/bc_run.py); `<lead>+<subagent>` model argument).
- **Limits:** the Sonnet lead researches longer than Haiku did, and four runs hit the runner's 1-hour limit or Claude Code's 32,000-token output cap (three for Anthropic's design, one for the single agent). Those questions were rerun from scratch, and from then on both setups ran with a 2-hour limit and a 64,000-token cap. No answer was scored from a run that hit a limit.

### Results

| Setup | Correct | Mean | 95% CI | Paired diff vs single | p | Cost | Cost per correct |
|---|---|---|---|---|---|---|---|
| single agent, Sonnet 4.6 | 17/20 | 0.85 | [0.70, 1.00] | — | — | $80.40 | $4.73 |
| orchestrator_workers, Sonnet 4.6 lead + Haiku 4.5 subagents | 12/20 | 0.60 | [0.40, 0.80] | -0.25, 95% CI [-0.45, -0.10] | 0.062 | $74.28 | $6.19 |

For reference, on the same 20 questions with Haiku 4.5 for every agent: single agent 7/20, Anthropic's design 6/20.

### What it shows

- **The published model mix did not help here; it trended worse.** The single Sonnet agent got 5 more questions right (p = 0.062, one comparison, so no correction applies). The lead delegated on all 20 questions, so this tests the design as intended.
- **A stronger model mattered far more than the architecture:** moving from Haiku to Sonnet took the single agent from 7/20 to 17/20.
- **Not a reproduction of Anthropic's 90.2%.** Their figure is on an internal eval with Opus 4 and Sonnet 4; this is 20 BrowseComp questions with Sonnet 4.6 and Haiku 4.5. A likely factor: the subagents here are a weaker model doing the actual searching, and on BrowseComp the searching is most of the work.
- Contamination scan: no answer-key access or dataset-page lookups in any of the 267 sessions.
- Raw data: [grid-bc-modelmix-2026-12-23.json](results/grid-bc-modelmix-2026-12-23.json).

## GPQA Diamond: Google's AI co-scientist, 2026-12-23

### Setup

- **Question:** does Google's co-scientist design (`tournament_evolution`) beat a single agent on the benchmark Google reported for it? Google's paper gives "a top-1 accuracy of 78.4%" on GPQA Diamond with Gemini 2.0, and an ablation where Evolution raised accuracy "from 70.9% to 75.4%" ([SOURCE.md](../patterns/tournament_evolution/SOURCE.md)).
- **Model:** every agent is Claude Haiku 4.5 (`claude-haiku-4-5`), checked against the served model on every row.
- **Code:** the repo's own `patterns/*/pattern.py` as it was on 2026-12-23 (the co-scientist's supervisor prompt was fixed afterwards, see below), on the learning harness. Each model call is one headless `claude -p` session ([`claude_code_llm.py`](../src/swarmbench/claude_code_llm.py)); harness tools are offered through structured output. Agents get the harness's workspace tools, including `run_python`.
- **Questions:** OpenAI simple-evals sampling (`random.Random(0)`, 40 questions, answer order shuffled per question). The single agent ran all 40; the co-scientist ran the first 20 of the same sample, with the same orderings.
- **Scoring:** simple-evals' answer regex; an answer with no final letter scores 0. The audit ([build_grid.py](../benchmarks/build_grid.py)) recomputes every score from the question file instead of trusting the stored one.
- **Runner:** [`benchmarks/gpqa/gpqa_run.py`](../benchmarks/gpqa/gpqa_run.py).

### Results

<!-- publish:table grid-gpqa-haiku45-2026-12-23 -->
| Architecture | gpqa_diamond |
|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.62 |
| [tournament_evolution](../patterns/tournament_evolution/README.md) | 0.90 |
<!-- /publish -->

On the same 20 questions:

| Setup | Correct | Mean | 95% CI | Paired diff vs single | p (Holm) | Cost | Cost per correct | Median time per question |
|---|---|---|---|---|---|---|---|---|
| single_agent | 14/20 | 0.70 | [0.50, 0.90] | — | — | $2.52 | $0.18 | 2 min |
| tournament_evolution | 18/20 | 0.90 | [0.75, 1.00] | +0.20, 95% CI [0.00, +0.40] | 0.218 | $156.03 | $8.67 | 68 min |

The co-scientist got 5 questions right that the single agent missed, and missed 1 that the single agent got right.

**Sensitivity check: answer format.** The official scorer needs the answer in a set format. The single agent gave four correct answers in another format, and they count as wrong above. Counting them, it scores 15/20 on the shared questions (29/40 on all of its own), and the comparison becomes 18/20 against 15/20 (p = 0.38).

**Known fault in these runs (found 2026-12-28).** The supervisor should only turn the task into judging criteria. In these runs it often solved the question as well: on at least 11 of the 20 questions, including all 5 the co-scientist won and the 1 it lost to the single agent, its first call named the answer the design finally gave. That text goes into every later agent's prompt, so the reviews and the tournament weren't judging independently. The score is what the design as built achieved, but it is not evidence that the tournament helped. `pattern.py` now tells the supervisor not to solve the task; in a check on the same 20 questions, none of its new criteria named an answer. **The 18/20 above is from the old version. The fixed version has not been benchmarked.**

### What it shows

- **Directionally positive, not significant.** 18/20 against 14/20, p = 0.22 (paired sign-flip test). At n = 20 the smallest detectable difference is about 0.43 (see the power table below), so a 0.20 gain can't be separated from chance.
- **About 60× the cost.** A median of 118 model calls per question (42-181), $7.80 a question against $0.13, and about 35× the wall-clock time.
- **Consistent with Google's direction.** Google reported 78.4% top-1 with Gemini 2.0; here the design scored 90% on 20 questions with Haiku 4.5, against a 70% single-agent baseline on the same questions. Different model, sample and harness, so the numbers aren't directly comparable.

### Contamination and limitations

- [contamination_scan.py](../benchmarks/contamination_scan.py) found no answer-file access or network code in any run (the 40 single-agent runs and the 20 co-scientist traces). GPQA's questions are written to resist web lookup, and no agent here had web tools.
- One run per question. Interrupted questions (usage limits, memory stops, standby) were set aside and rerun from scratch; no partial run was scored.
- Unlike the other benchmarks, both setups run on the same harness with the same workspace tools, so the single agent doesn't get Claude Code's default system prompt here. The co-scientist's role prompts are its own, so prompt and structure still change together.

## Published benchmarks on Haiku 4.5, 2026-12-16

### Setup

- **Model:** every solving agent in every architecture is Claude Haiku 4.5 (`claude-haiku-4-5-20251001`). No architecture gets a stronger model for any role.
- **Runtime:** every agent runs in Claude Code.
  - **BrowseComp and AssistantBench:** headless `claude -p` sessions, driven by `bc_run.py` and `ab_run.py`.
  - **τ-bench:** headless `claude -p` sessions too, driven by `tau_run.py`. These runs are from 2026-12-28 and replace [invalid ones](#replaced-the-first-τ-bench-runs).
- **Other models:**
  - Claude Sonnet 5.5 plays τ-bench's simulated customer, with τ-bench's exact user prompt. It is the same for every architecture. Each conversation is capped at 15 customer turns.
  - Claude Sonnet 4.6 grades BrowseComp, using simple-evals' grader template word for word.
- **Architectures:** each is built from its authors' published prompts and structure. Per-agent tools and roles are part of each design, so they are kept as published. Where a design had to be adapted to a benchmark, the table below says so.
- **Harness:** these runs don't use the repo's offline harness and generated tasks (`src/swarmbench`, `tasks/`). That harness's rules (four shared workspace tools, a token cap, deterministic graders only) don't apply here. Instead, every agent step runs through the same Claude Code harness with the benchmark's own tools, and scoring is the benchmark's own. For two benchmarks, that scoring involves a model: τ-bench's simulated customer and BrowseComp's LLM grader.

| Setup | Source | Configuration used |
|---|---|---|
| `single_agent` | baseline | One Claude Code agent. **BrowseComp:** WebSearch and WebFetch, with no code execution. **AssistantBench:** WebSearch, WebFetch and Bash for running code. **τ-bench:** τ-bench's own tools. |
| `orchestrator_workers` | Anthropic's multi-agent research system | The lead and subagent prompts from Anthropic's cookbook, verbatim. The lead plans, spawns research subagents and writes the answer. The lead and its subagents have WebSearch and WebFetch; no code execution. The citation pass is not run; it adds citations but doesn't change the answer. |
| `swarm_handoff` | OpenAI Swarm | **τ-bench (adapted):** OpenAI Swarm's airline customer-service example, mapped onto τ-bench's retail domain. Triage and router agents with transfer functions only, and specialists (cancel, modify, return, exchange, account) that each have only their own store tools and their own policy section. **Web benchmarks (adapted):** OpenAI has published no web-research swarm. This uses the research-agent example from the OpenAI Agents SDK's multi-agent documentation: Research, Planning and Report-writing agents sharing one conversation. The research agent has the web and code tools. The active agent may transfer the conversation; the agent that replies without transferring gives the answer. |
| `dual_ledger` | Microsoft's Magentic-One | The Orchestrator prompts, Task Ledger and Progress Ledger loop, stall counter and re-planning from Microsoft's open-source code, unchanged. The team is WebSurfer, Coder, FileSurfer and ComputerTerminal. **Adapted:** WebSurfer browses with WebSearch and WebFetch, not a real Chromium browser. |

- **Benchmarks:**
  - **τ-bench retail:** test tasks 0-19, scored by τ-bench's own reward. This is LangChain's benchmark of the swarm vs supervisor designs.
  - **BrowseComp:** 50 questions from the official sample (`random.Random(0)`), with simple-evals' prompt and grader. Anthropic's research system targets this kind of hard web research.
  - **AssistantBench:** all 33 dev-set questions, scored by the official `question_scorer`, which gives partial credit for close answers. This was Magentic-One's web benchmark.
- One run per question.

### Results

Each cell is the mean score: τ-bench reward, BrowseComp correct, AssistantBench accuracy.

<!-- publish:table grid-haiku45-2026-12-16 -->
| Architecture | assistantbench | browsecomp | tau_retail |
|---|---|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.22 | 0.30 | 0.90 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.36 | 0.34 | 0.90 |
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.37 | 0.38 | 0.70 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 0.38 | 0.55 | not run |
<!-- /publish -->

**Magentic-One on BrowseComp ran only the first 20 of the 50 questions.** Its team makes many model calls per question: a median of 12, with a maximum of 49, and up to 50 minutes per question. All four setups on those same 20 questions:

| Setup | Correct | Mean | 95% CI | Cost | Cost per correct |
|---|---|---|---|---|---|
| single_agent | 7/20 | 0.350 | [0.150, 0.550] | $11.35 | $1.62 |
| orchestrator_workers | 6/20 | 0.300 | [0.100, 0.500] | $41.43 | $6.90 |
| swarm_handoff | 6/20 | 0.300 | [0.100, 0.500] | $18.77 | $3.13 |
| dual_ledger | 11/20 | 0.550 | [0.350, 0.750] | $109.83 | $9.98 |

### Confidence intervals, paired differences and cost

The table is generated by `python benchmarks/grid_stats.py docs/results/grid-haiku45-2026-12-16.json`.

- **Intervals:** 95% percentile bootstrap, 10,000 resamples, seed 0. They are descriptive; with 20-50 questions they are approximate.
- **Diff vs single:** the paired difference from the single agent on the same questions.
- **p:** a two-sided paired sign-flip permutation test.
- **Holm p:** p corrected for the eight comparisons against the single agent, using Holm's method. **A difference is treated as real only if its Holm p is below 0.05.**
- **Cost:** the solver's API cost as reported by Claude Code. The simulated customer's cost is left out.

| Benchmark | Setup | n | Mean | 95% CI | Diff vs single (paired) | 95% CI of diff | p | Holm p | Cost | Cost per correct |
|---|---|---|---|---|---|---|---|---|---|---|
| tau_retail | single_agent | 20 | 0.900 | [0.750, 1.000] | — | — | — | — | $3.77 | $0.21 |
| tau_retail | orchestrator_workers | 20 | 0.900 | [0.750, 1.000] | +0.000 (n=20) | [+0.000, +0.000] | 1.000 | 1.000 | $4.75 | $0.26 |
| tau_retail | swarm_handoff | 20 | 0.700 | [0.500, 0.900] | -0.200 (n=20) | [-0.400, -0.050] | 0.124 | 0.622 | $4.47 | $0.32 |
| browsecomp | single_agent | 50 | 0.300 | [0.180, 0.440] | — | — | — | — | $34.89 | $2.33 |
| browsecomp | orchestrator_workers | 50 | 0.340 | [0.220, 0.480] | +0.040 (n=50) | [-0.140, +0.220] | 0.823 | 1.000 | $113.69 | $6.69 |
| browsecomp | swarm_handoff | 50 | 0.380 | [0.240, 0.520] | +0.080 (n=50) | [-0.060, +0.220] | 0.422 | 1.000 | $50.28 | $2.65 |
| browsecomp | dual_ledger | 20 | 0.550 | [0.350, 0.750] | +0.200 (n=20) | [+0.050, +0.400] | 0.127 | 0.622 | $109.83 | $9.98 |
| assistantbench | single_agent | 33 | 0.220 | [0.115, 0.339] | — | — | — | — | $9.64 | $1.33 |
| assistantbench | orchestrator_workers | 33 | 0.355 | [0.221, 0.499] | +0.135 (n=33) | [+0.003, +0.271] | 0.059 | 0.353 | $20.32 | $1.73 |
| assistantbench | swarm_handoff | 33 | 0.369 | [0.241, 0.501] | +0.149 (n=33) | [+0.053, +0.253] | 0.008 | 0.058 | $17.25 | $1.42 |
| assistantbench | dual_ledger | 33 | 0.383 | [0.262, 0.510] | +0.163 (n=33) | [+0.072, +0.264] | 0.001 | 0.012 | $43.47 | $3.44 |

On AssistantBench, "cost per correct" divides the cost by the summed accuracy score, which includes partial credit.

### What it shows

- **On the raw answers, one difference survives the correction for multiple comparisons, but it does not survive equalising the answer format** (see the [sensitivity check](#assistantbench-answer-format-sensitivity-check-and-prompt-control) below). On AssistantBench, Magentic-One beat the single agent: 0.383 against 0.220, a paired difference of +0.163 with Holm p = 0.012. Its Orchestrator used the whole team (WebSurfer 77 times, Coder 32, ComputerTerminal 26). The design comes with its own published prompts, so the gain is the design plus its prompts, not structure alone.
- **The other differences are suggestive, not established.**
  - **The OpenAI research swarm on AssistantBench:** +0.149 (p = 0.008 before correction, 0.058 after). Its Research agent answered every question without handing off, so any gain comes from its prompt and setup, not from agents working together.
  - **Anthropic's research system on AssistantBench:** +0.135 (p = 0.059, 0.35 after).
  - **Magentic-One on BrowseComp,** on its 20 questions: 11 correct against the single agent's 7 (p = 0.13).
  - **OpenAI's customer-service swarm on τ-bench:** 14/20 against the single agent's 18/20 (p = 0.12, 0.62 after).
  - **Everything else is close to zero:** Anthropic's research system and the swarm on the full 50 BrowseComp questions, and Anthropic's design on τ-bench, which tied at 18/20.
- **Contamination correction.** Three AssistantBench answers came from AssistantBench's own dataset page and are scored as wrong (details under Limitations). Before this correction, the swarm's AssistantBench result was the one that survived (Holm p = 0.035) and Magentic-One's did not; the correction removed one correct answer from the single agent and two (one fully, one partly correct) from the swarm.
- **Direction of the results:**
  - On the web-research benchmarks, every multi-agent design scored at or above the single agent, except two on BrowseComp's 20-question subset.
  - On customer service, the swarm scored lower.
  - More runs would be needed to confirm either pattern.
- **Cost:** on BrowseComp and AssistantBench, multi-agent runs cost 1.4-10× as much, and the single agent had the lowest or near-lowest cost per correct answer. On τ-bench, Anthropic's design cost 1.3× and the customer-service swarm 1.2× the single agent. Magentic-One's BrowseComp answers cost $9.98 each, against $1.62 for the single agent on the same questions.

### AssistantBench: answer-format sensitivity check and prompt control

**Prompt control.** The reviewer-requested control is one agent given the OpenAI swarm's Research-agent instructions and tools (web search, fetch, shell), with no handoffs and no multi-agent framing ([`ab_run.py`](../benchmarks/assistantbench/ab_run.py), `single_agent_research_prompt`). The swarm's Research agent never handed off, so this separates its prompt from its structure. On the raw answers it scored 0.14, below both the single agent (0.22) and the swarm (0.37).

**Why: answer format.** AssistantBench's official scorer compares the answer text with the gold answer, so a correct answer inside prose scores lower than the same answer given bare. Every setup was told to answer "with only the final answer, with no explanation", but they complied very differently:

| Setup | Median answer length | Answers over 100 characters |
|---|---|---|
| single_agent | 483 characters | 28 of 33 |
| prompt control | 524 | 28 |
| orchestrator_workers | 18 | 8 |
| swarm_handoff | 8 | 2 |
| dual_ledger | 20 | 2 |

The swarm's handoff framing tells the replying agent its reply "goes directly to the user ... in exactly the format the task asks for", and Magentic-One and Anthropic's design end with a final-answer step. The two plain single agents run on Claude Code's default system prompt and answered in prose.

**Sensitivity check.** Every setup's saved answer was passed through the same extraction call before official scoring: Haiku 4.5, no tools, shown only the question and the response, and told not to add, correct or complete anything ([`ab_extract.py`](../benchmarks/assistantbench/ab_extract.py)). Every changed single-agent score was checked by hand: each extracted answer appears in the original response. Contaminated answers stay scored as wrong.

| Setup | Raw answers | After extraction | Diff vs single after extraction (paired) | 95% CI | p | Holm p | Cost per correct |
|---|---|---|---|---|---|---|---|
| single_agent | 0.220 | 0.335 | — | — | — | — | $0.87 |
| prompt control | 0.141 | 0.382 | +0.048 | [-0.079, +0.175] | 0.469 | 0.938 | $1.21 |
| orchestrator_workers | 0.355 | 0.457 | +0.122 | [+0.006, +0.241] | 0.057 | 0.228 | $1.35 |
| swarm_handoff | 0.369 | 0.369 | +0.034 | [-0.070, +0.129] | 0.531 | 0.938 | $1.42 |
| dual_ledger | 0.383 | 0.410 | +0.075 | [-0.032, +0.182] | 0.191 | 0.573 | $3.21 |

**What it means:**
- Most of the raw multi-agent advantage on AssistantBench was answer formatting. After extraction, no setup differs significantly from the single agent; Anthropic's research system comes closest (+0.12, Holm p = 0.23).
- The swarm's gain was its prompt and answer framing, not teamwork: the prompt control matches it after extraction (0.38 against 0.37).
- The raw results stay as the primary, pre-specified scoring; this check is reported because it changes the conclusion. Raw data: [grid-ab-control-haiku45-2026-12-23.json](results/grid-ab-control-haiku45-2026-12-23.json), [grid-ab-extracted-haiku45-2026-12-23.json](results/grid-ab-extracted-haiku45-2026-12-23.json).
- BrowseComp is graded by an LLM judge that extracts the answer, τ-bench checks the final database state, and GPQA reads the "Answer: X" line, so this formatting effect is specific to AssistantBench.

### What the agents actually did

- **The research swarm never handed off on the web benchmarks.** The Research agent answered every BrowseComp (50/50) and AssistantBench (33/33) question itself, without transferring to the Planning or Report-writing agent. Its gains over the single agent therefore come from its prompt and setup, not from handoffs.
- **Anthropic's research system did delegate on BrowseComp:**
  - 25 of 50 questions used 1 subagent.
  - The other 25 used between 2 and 16.
  - On τ-bench the lead spawned only 1 subagent in 20 conversations.
  - Subagent counts weren't recorded for AssistantBench.
- **Magentic-One used its whole team:**
  - **BrowseComp (20 questions):** the Orchestrator chose WebSurfer 96 times, Coder 15 and ComputerTerminal 6. It re-planned after a stall 12 times, and ended satisfied on 18 questions.
  - **AssistantBench (33 questions):** WebSurfer was chosen 77 times, Coder 32 and ComputerTerminal 26.
- **Magentic-One on τ-bench was dropped.** Its first conversation ran for 3 hours and 25 store actions without finishing. Its agents invented user IDs (`user_id_123456`) instead of looking them up, and repeated lookups. They also sent the Orchestrator's internal text ("[Orchestrator] …") to the customer. Magentic-One was designed for web and file tasks, not for a live conversation with a customer, so it has no τ-bench score.

### Limitations

- **Small samples, one run each:** 20 τ-bench tasks, 50 BrowseComp questions (20 for Magentic-One) and 33 AssistantBench questions. The table gives the smallest difference from the single agent that each sample could reliably detect: 80% power, two-sided α = 0.05, at the single agent's score, using the unpaired normal approximation. Pairing on the same questions lowers these numbers somewhat, and the Holm correction raises them. Real effects smaller than this would usually be missed, so "no significant difference" here means "no large difference", not "no difference".

  | Benchmark | Questions | Single-agent score | Detectable difference |
  |---|---|---|---|
  | τ-bench retail | 20 | 0.90 | about 0.27 |
  | BrowseComp | 50 | 0.30 | about 0.26 |
  | BrowseComp, first 20 | 20 | 0.35 | about 0.42 |
  | AssistantBench | 33 | 0.22 | about 0.29 |
  | GPQA Diamond, first 20 | 20 | 0.62 | about 0.43 |

- **Three of nine architectures.** This section covers three designs. The other six are in the SWE-bench and GPQA sections above.
- **Magentic-One's stall counter:** the runs use the rule in the original code, where the count never goes down until a re-plan. Microsoft's later versions lower it by one on each step that makes progress, so they re-plan less. It could only matter in runs that re-planned: 1 of 33 on AssistantBench and 5 of 20 on BrowseComp.
- **One weak model for every role.** The original systems used stronger models, and often mixed them:
  - Anthropic reported an Opus 4 lead with Sonnet 4 subagents.
  - Magentic-One used GPT-4o, and o1-preview in one variant.

  These results answer "what does the design add when every agent is the same small model?" They don't replicate the published numbers.
- **Code execution differs on BrowseComp.** There, the single agent and Anthropic's design had web search and fetch only. The swarm's research agent (Bash) and Magentic-One (Coder and ComputerTerminal) could also run code. Part of Magentic-One's and the swarm's BrowseComp scores may come from that, not from their structure. On AssistantBench, every setup could run code, including the single agent, so this doesn't affect the one significant result.
- **Answer keys and web contamination.** Agents with a shell ran on the machine that also held the benchmark files, with permissions skipped. Every saved transcript of every published run was searched for access to answer files or the benchmark folder: no solving agent read, listed or searched for one. The dropped Magentic-One τ-bench attempt did browse the τ-bench folder; it has no published score. On the web, agents could find the benchmarks themselves. Three AssistantBench answers relied on AssistantBench's dataset page on Hugging Face, and are scored 0 in the published data (`"contaminated"` in the grid file records each one and why):
  - single agent, task `291b53e665b4`: fetched the dataset page and cited it;
  - swarm, tasks `291b53e665b4` and `b36ef2d8f264`: a web-search summary drew on the dataset page and stated the gold answer, which the agent then submitted.

  On BrowseComp, a dataset page holding question `bc06`'s text (not its answer) was fetched by two setups; both were graded wrong on it. A list of blocked domains would prevent this in future runs.
- **System prompts differ by design, and the single agent's is Claude Code's default.** The single agent runs with Claude Code's own system prompt, a general-purpose agentic prompt. Each multi-agent setup runs with its authors' published prompts instead. So a difference between a design and the single agent is the design *plus* its prompts, not the structure alone. The AssistantBench swarm result shows this matters: that swarm never handed off, so its gain comes from its research-agent prompt. A single agent given the same prompt isolates the structure. That control was run on 2026-12-23 and matched the swarm; see [the prompt control](#assistantbench-answer-format-sensitivity-check-and-prompt-control).
- **BrowseComp grading.** simple-evals counts a judge reply with no parsable `correct: yes|no` as wrong. Here such a question is left ungraded, and `build_grid.py` refuses to publish the cell. None occurred: all 170 published answers had a parsable verdict.
- **No real browser.** Magentic-One's WebSurfer browses with WebSearch and WebFetch, not a Chromium browser with screenshots and clicking.
- **AssistantBench** uses the public dev set, because test-set answers are hidden.
- **Magentic-One on BrowseComp** covers the first 20 of the 50 sampled questions, to keep its cost and run time manageable. The table above compares every setup on those same 20.
- **Re-runs:** some runs were interrupted by usage limits, the laptop sleeping or memory pressure. Interrupted and errored results were meant to be set aside and re-run from scratch, but five were missed and scored (see [above](#invalid-and-being-rerun-found-2026-12-28)). `benchmarks/build_grid.py` refuses to publish a cell containing any failed call, error result or usage-limit message, and it recomputes every score from the raw outputs.

### Reproducing

- **Runners:**
  - `benchmarks/tau_bench/tau_run.py` (with the τ-bench bridge and roles next to it)
  - `benchmarks/browsecomp/bc_run.py` and `bc_grade.py`
  - `benchmarks/assistantbench/ab_run.py`
- **Contamination:** `python benchmarks/contamination_scan.py sessions <run folder>` (or `traces <run dir>` for harness runs) lists every question where an agent touched an answer file, fetched the benchmark's own pages, saw them in a result, or ran networked code. Confirmed cases go into the grid config as `"contaminated"`.
- **Scores:** `python benchmarks/build_grid.py <config.json> <out.json>` recomputes every score from the raw output folders, applies the contamination list and audits each cell. `benchmarks/grid_stats.py` produces the table above.
- **Published data:** [grid-haiku45-2026-12-16.json](results/grid-haiku45-2026-12-16.json) holds per-question scores and costs. Answers aren't published, so the benchmarks' answer keys aren't leaked.

## Calibration: choosing benchmarks with headroom

Before the comparison, the single agent was run alone to find benchmarks it doesn't already solve.

| Benchmark | Single-agent score | Used? |
|---|---|---|
| τ-bench retail, tasks 0-9 | Opus 5.5 10/10, Sonnet 5.5 10/10 | No: no headroom |
| τ-bench retail, tasks 0-19 | Haiku 5.5 16/20, Haiku 4.5 17/20 | Yes, on Haiku 4.5 |
| GPQA Diamond, 40 questions | Haiku 5.5 38/40, Opus 5.5 37/40, Sonnet 5.5 35/40 | No: the architecture it suits (Google's AI co-scientist) is not in this comparison |
| BrowseComp | Opus 5.5 16/18 graded, on the first 20 of the sample (see the notes in the calibration file); Haiku 4.5 15/50 | Yes, on Haiku 4.5 |
| GAIA | not run | No: gated behind a Hugging Face login |

**Which model was used.** Probing full model IDs showed that `claude-haiku-4-5` is served as requested. It is the oldest and weakest Claude model available, which leaves the most room for an architecture to help. Raw calibration numbers: [calibrations-2026-12-06.json](results/calibrations-2026-12-06.json).

## Replaced: the first τ-bench runs

The first τ-bench results (published 2026-12-16: single agent 17/20, Anthropic's research system 17/20, OpenAI's swarm 10/20) were invalid and are no longer used. They ran as Claude Code workflows. In the swarm's runs only, that tool added one of the operator's own chat messages (such as "what is the status here ???") to every agent's prompt, marked as overriding its task, and in some of them also this git repository's state. In 6 of the swarm's 20 chats, agents sent out status reports or setup text.

All 60 chats were rerun on 2026-12-28 with [`tau_run.py`](../benchmarks/tau_bench/tau_run.py), using the same prompts, tasks and models:

- **Isolation:** each agent step is its own session, started in an empty folder with the same short system prompt. No store message in the 60 chats contains setup text.
- **What Claude Code still adds:** the signed-in account's email and some computer details, in every session of every setup. Agents were told to ignore them, and none used the email in these 60 chats.
- **Other fixes, the same for every setup:** the runner delivers the store's messages itself, because shell quoting used to cut some short, and a chat ends once the customer is transferred to a human.
- **Set aside:** 7 chats timed out when the laptop slept (3 swarm, 2 single agent, 2 Anthropic) and were rerun from the start. Before the final settings were fixed, a trial finished 12 chats; none of them count.
- **All logs:** [`evidence/tau_bench`](../evidence/tau_bench).

## Earlier τ-bench runs with a generic swarm

Before the faithful customer-service swarm was built, τ-bench ran with a generic three-agent swarm in which every agent had the same tools. Its first agent answered every turn and never handed off, so it behaved as a single agent: 18/20 on Haiku 4.5 and 19/20 on Haiku 5.5. These runs aren't part of the comparison above, because they don't follow OpenAI's design. The data is kept in [tau-bench-haiku45-2026-12-06.json](results/tau-bench-haiku45-2026-12-06.json) and [tau-bench-2026-12-06.json](results/tau-bench-2026-12-06.json).
