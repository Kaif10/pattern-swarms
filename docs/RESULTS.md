# Results

Does a published multi-agent architecture beat one agent with the same model and tools? This page compares each of the repo's nine architectures with a single agent on at least one public benchmark, using the benchmark's official data and scorer.

**No design reliably beat one agent.** Several scored a little higher and most cost more. With 20 to 50 tasks per test, only a large difference would show up as reliable, so this means "no large gain on short tasks", not "no gain".

These aren't recreations of the labs' own experiments. Several designs were built for projects that take days; [How our setup differs from the labs'](HARNESSES.md) lists the differences design by design.

## What was rerun, and why (28-29 December 2026)

An independent check of the raw logs found faults in this repo's setup, not in the designs. The affected runs were redone from scratch, and a second independent check read the new logs before anything was published.

| Result | Fault | Now |
|---|---|---|
| `planner_generator_evaluator`, SWE-bench | Agents that called a tool directly were told it didn't exist, so the evaluator failed work it had never opened | Rerun: 16/20 (was 15/20) |
| `agent_teams`, SWE-bench | The same tool fault, and two edits to one file in one reply could overwrite each other | Rerun: 15/20 (was 14/20) |
| `single_agent`, SWE-bench | Rerun so the two designs above have a fair comparison | Rerun: 14/20 (was 14/20) |
| `orchestrator_workers`, AssistantBench | The lead could start Claude Code's own helpers instead of Anthropic's research subagents | Rerun |
| `orchestrator_workers`, BrowseComp | The same fault, and four cut-off runs had been scored as wrong | Rerun, but [inconclusive](#browsecomp-anthropics-research-system-inconclusive) |
| `dual_ledger`, AssistantBench | One of 33 questions was scored on a connection error | That question rerun |
| All web results | Two more sources of leaked answers were found | [Rescored, the same rule for every setup](#limitations) |
| Sonnet and Haiku mix, BrowseComp | 16 of 105 subagents were Claude Code's own helpers | Not rerun, [not used as evidence](#browsecomp-with-anthropics-published-model-mix-2026-12-23) |

The other three SWE-bench designs also had the tool fault. Most of their agents recovered, so their scores stand, with a note.

## Why the results came out this way

Read from the run logs after scoring. The logs are in [`evidence/`](../evidence/README.md), with a script that recounts the main claims. These explain individual tasks; they are not statistical evidence, and the samples are too small to generalise from.

| Design | Result | What the logs show |
|---|---|---|
| Anthropic's planner, generator, evaluator (SWE-bench) | 16/20 vs 14/20 | It fixed the same 14 bugs as the single agent, plus two. **django-15268:** its planner saw that two different kinds of operation must be able to pass each other. The other two setups only merged operations of the same kind. **sympy-16766:** all three add the same method, except for one call: `str(base)` against the single agent's `self._print(base)`. |
| Anthropic's agent teams (SWE-bench) | 15/20 vs 14/20 | It fixed the same 14 bugs, plus sympy-16766, by the one-call difference above. On django-15268 its tester confirmed the wrong behaviour as correct. |
| OpenAI's customer-service swarm (τ-bench) | 14/20 vs 18/20 | All three setups failed tasks 5 and 19. The swarm alone also failed four. **3:** the triage agent can't look anything up, so the customer never got the T-shirt count they asked for. **13 and 14:** the customer went to the account agent, which can't do returns; it sent them to a human instead of back to triage. That agent is this repo's addition to OpenAI's example. **18:** the return was done, but the customer wavered and was sent to a human. |
| OpenAI's research swarm (web) | 18/50 vs 14/50; 0.33 vs 0.32 | It never handed off in 83 questions: the first agent already had web search and could finish alone. So this doesn't test teamwork. |
| Anthropic's research system (τ-bench) | 18/20 vs 18/20 | The lead started only 1 subagent in 20 conversations, so it worked almost entirely as one agent. |
| Anthropic's research system (AssistantBench) | 0.40 vs 0.38 | On 31 of 33 questions the lead started exactly one subagent, so this is barely a test of teamwork either. |
| Cursor's recursive planners (SWE-bench) | 16/20 vs 14/20 | Its one loss to the single agent, django-13821, came from two clashing orders: one worker updated the SQLite version check to 3.9.0, another was told to remove checks for versions below 3.9.0, and the deletion won the merge. No planner ever started a subplanner, so the recursion was never used. |
| Cognition's writer + reviewer (SWE-bench) | 16/20 vs 14/20 | One of its two extra fixes was the reviewer's: on matplotlib-22865 it caught a fix that was too broad. On sympy-24066 the writer already had the final fix before the review. |
| Google's co-scientist (GPQA) | 18/20 vs 14/20 | On all 5 questions it won, its first call had already named the answer. That is a [fault in our build](#gpqa-diamond-googles-ai-co-scientist-2026-12-23), fixed since but not rerun. |
| Magentic-One (BrowseComp) | 10/20 vs 6/20 | On the 4 questions it won, the single agent gave up once and settled on the wrong person three times. Magentic-One's ledger of confirmed and open facts may be why it kept looking. It also made about nine times as many searches (3,181 against 349). Not tested separately. |

**No explanation:** the one- and two-task differences of the claim board. They could be luck.

## SWE-bench Verified: the five coding designs

### Setup

- **Why this benchmark:** the authors of these five designs published case studies or guidance, not benchmark scores. SWE-bench Verified (fix a real GitHub issue, checked by the project's own tests) is the closest standard public test of coding agents.
- **Tasks:** 20 of the 500, sampled with `random.Random(0)`, the same for every setup. One run each.
- **Two batches.** On 2026-12-26 all five designs ran. On 2026-12-29 two of them and the single agent ran again on a corrected harness that gives agents real tools and blocks access outside the task folder. The harness changed between batches, so each design is compared only with the single agent from its own batch.
- **Agents:** each design's own `pattern.py` on the repo's harness ([`swe_run.py`](../benchmarks/swebench/swe_run.py)), every agent Haiku 4.5. Agents see the issue and the project's main package. The tests are not included, and the project's dependencies are not installed, so agents can't run the project's tests.
- **Scoring:** the official `swebench` 5.0.2 harness in Docker. The benchmark's own fix was scored first in the same environment and passed on all 20 tasks.
- **Evidence:** every patch and its official report is in [`evidence/swebench`](../evidence/swebench/README.md).

### Results

**Corrected harness, 2026-12-29**

<!-- publish:table grid-swebench-haiku45-2026-12-29 -->
| Architecture | swebench_verified |
|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.70 |
| [agent_teams](../patterns/agent_teams/README.md) | 0.75 |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/README.md) | 0.80 |
<!-- /publish -->

| Setup | Fixed | 95% CI | Fixed that the single agent missed / missed that it fixed | p | Holm p | Cost per task | Cost per fix |
|---|---|---|---|---|---|---|---|
| single_agent | 14/20 | 0.50–0.90 | — | — | — | $1.63 | $2.32 |
| agent_teams | 15/20 | 0.55–0.95 | 1 / 0 | 1.000 | 1.000 | $4.54 | $6.05 |
| planner_generator_evaluator | 16/20 | 0.60–0.95 | 2 / 0 | 0.499 | 0.998 | $4.67 | $5.83 |

**First harness, 2026-12-26**

<!-- publish:table grid-swebench-haiku45-2026-12-26 -->
| Architecture | swebench_verified |
|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.70 |
| [single_writer_reviewer](../patterns/single_writer_reviewer/README.md) | 0.80 |
| [recursive_planners](../patterns/recursive_planners/README.md) | 0.80 |
| [claim_board](../patterns/claim_board/README.md) | 0.80 |
<!-- /publish -->

| Setup | Fixed | 95% CI | Fixed that the single agent missed / missed that it fixed | p | Holm p | Cost per task | Cost per fix |
|---|---|---|---|---|---|---|---|
| single_agent | 14/20 | 0.50–0.90 | — | — | — | $1.90 | $2.72 |
| single_writer_reviewer | 16/20 | 0.60–0.95 | 2 / 0 | 0.499 | 1.000 | $1.90 | $2.38 |
| recursive_planners | 16/20 | 0.60–0.95 | 3 / 1 | 0.625 | 1.000 | $3.47 | $4.33 |
| claim_board | 16/20 | 0.60–0.95 | 2 / 0 | 0.499 | 1.000 | $14.34 | $17.92 |

### What it shows

- **No design is reliably better or worse than one agent here.** In the corrected batch, all three setups fixed the same 14 tasks and none fixed four; the whole difference is two tasks. In the first batch, 13 tasks were fixed by all four setups and three by none.
- **The teams did work as teams.** In the corrected runs, agent teams created 50 teammates and used at least one on all 20 tasks. The evaluator opened files and ran code in every round. Recursive planners delegated on all 20 (54 tasks handed out). The claim board ran 12 agent sessions on each task (4 agents, 3 each), plus one to report the answer.
- **Cost.** Agent teams cost 2.8 times and planner-generator-evaluator 2.9 times as much as the single agent. Writer + reviewer cost the same as its single agent; the claim board cost about 7.5 times as much.

### Limitations

- **A grading fault that cost money, not fixes.** The evaluator sometimes wrote `product_depth` for "product depth", and our code read that as ungraded, so it failed a round that had passed. Three finished tasks (astropy-8707, django-13821, django-15851) were sent round again, and sympy-24213 was failed in its last round. No source file changed afterwards, so the patches and scores are unaffected. Without the extra rounds the design would have cost at least $82 instead of $93 (2.5 times the single agent instead of 2.9). Fixed, with a test.
- **Agents forget their reasoning between steps.** Each model call is a fresh session that sees a record of past steps, not the earlier private reasoning. Agents often reread lines they had already seen in full: roughly 45% of the single agent's reads, 35% of planner-generator-evaluator's and 20% of agent teams' (the exact share depends on how a reread is counted). Our harness is the likely cause. On matplotlib-22865 the single agent reread the same lines until it ran out of turns and submitted nothing. That is scored as a miss, as the official harness does with an empty patch.
- **The turn limit favours teams.** It applies each time an agent is given work (40 calls), so the single agent has the smallest total budget. It reached the limit on 4 of 20 tasks in the corrected runs.
- **Malformed tool calls.** In the corrected runs, 19 (single agent), 62 (agent teams) and 96 (planner-generator-evaluator) calls arrived without a required argument, and roughly 18, 37 and 48 more had a garbled line number. Nearly all were recovered at the cost of a turn. The one that mattered was the single agent's last call on matplotlib-22865; the edit it held would very likely have failed the tests, because another setup's patch with the same logic did.
- **One task came from the trial.** sympy-13372 ran during the final trial, just before the last edits to the runner and its guard. Earlier trial runs of it were discarded.
- **Notes on the first batch.** The tool fault hit some agents: 7 of 54 Cursor workers and 3 of 240 claim-board sessions. At most two claim-board agents ran at once, although four were configured, because the runner allowed two at a time to fit one laptop. The same cap applied to every SWE-bench team, in both batches. 9 of Cognition's 29 reviews read no file (7 used no tools at all). Three runs installed a missing package (mpmath) on the machine: `recursive_planners` on sympy-24213, and two `agent_teams` runs since replaced. No run in either batch showed the benchmark's answer.
- **Costs are reported by Claude Code.** First-batch costs include some extra billed turns caused by the tool fault. The `--effort` setting was never passed on to Claude Code, so all runs used its default.
- **Small sample, little headroom.** With 20 tasks the smallest reliably detectable difference is about 0.41, and the single agent leaves only 0.30 above it, so even a perfect score would not be significant once corrected for the number of designs.
- **Short tasks.** A bug one agent fixes in a few minutes leaves little to share out. These results don't speak to the long projects several designs were built for.
- **Line endings, fixed and rerun (first batch).** The task files were first copied with Windows (CRLF) line endings while the harness writes LF, which caused or enlarged merge conflicts in designs that merge through git. Replaying every merge in all 40 `recursive_planners` and `claim_board` runs found five affected: `recursive_planners` on django-13821, sympy-13372 and sympy-19495, and `claim_board` on astropy-8707 and sphinx-9711. The runner now gives agents LF files (tested in `tests/test_swe_run.py`), and all five were discarded, rerun from scratch and rescored. Every outcome was the same as before. On django-13821 the design failed both times; in the rerun, the team removed the SQLite version check instead of raising it.
- **Reruns (first batch).** On matplotlib-22865, three setups (single agent, writer + reviewer, planner-generator-evaluator) first had access to a newer matplotlib installed on the machine. Those runs were discarded and repeated from scratch without it.
- **Contamination:** every run was scanned. No agent opened the benchmark's answers or another task's files.

## BrowseComp with Anthropic's published model mix, 2026-12-23

**Not used as evidence.** 16 of the 105 subagents were Claude Code's own helpers, without Anthropic's subagent prompt, and the subagents got weaker search advice than the lead ([details](#browsecomp-anthropics-research-system-inconclusive)). It was not rerun. The numbers are kept for the record.

**The fault is in the team's runs, not the single agent's.** The single Sonnet 4.6 agent had no subagents, so neither problem applies to it, and its 17/20 can still be read as one agent's score on these 20 questions. It is the comparison with the team that isn't used.

### Setup

- **Question:** Anthropic's research system used a stronger lead than its subagents: "a multi-agent system with Claude Opus 4 as the lead agent and Claude Sonnet 4 subagents outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval" ([SOURCE.md](../patterns/orchestrator_workers/SOURCE.md)). The main grid gives every agent Haiku 4.5. This run copies the published shape, a stronger lead with weaker subagents, and compares it, as Anthropic did, with a single agent on the lead's model.
- **Models:** Sonnet 4.6 lead with Haiku 4.5 subagents, against a single Sonnet 4.6 agent. Opus 4 and Sonnet 4 are no longer served, and Sonnet 4.6 over Haiku 4.5 keeps the same stronger-over-weaker relationship. The served models were checked in every session.
- **Questions:** the first 20 of the 50-question BrowseComp sample, the same 20 as Magentic-One's run. Same prompts, tools (web search and fetch) and Sonnet 4.6 judge as the main grid ([`bc_run.py`](../benchmarks/browsecomp/bc_run.py); `<lead>+<subagent>` model argument).
- **Limits:** the Sonnet lead researches longer than Haiku did, and four runs hit the runner's 1-hour limit or Claude Code's 32,000-token output cap (three for Anthropic's design, one for the single agent). Those questions were rerun from scratch, and from then on both setups ran with a 2-hour limit and a 64,000-token cap. No answer was scored from a run that hit a limit.

### Results

| Setup | Correct | Mean | 95% CI | Paired diff vs single | p | Cost | Cost per correct |
|---|---|---|---|---|---|---|---|
| single agent, Sonnet 4.6 | 17/20 | 0.85 | [0.70, 1.00] | — | — | $80.40 | $4.73 |
| orchestrator_workers, Sonnet 4.6 lead + Haiku 4.5 subagents | 11/20 | 0.55 | [0.35, 0.75] | -0.30, 95% CI [-0.50, -0.10] | 0.031 | $74.28 | $6.75 |

One of the design's answers (bc00) is struck because a paper that reprints the question appeared in its search results; it didn't appear in the single agent's.

### What it shows

- **A stronger model mattered far more than the architecture:** on Haiku, the single agent got 6 of these 20 questions right (8 in the later [rerun](#browsecomp-anthropics-research-system-inconclusive)); on Sonnet it got 17. The Sonnet agent cost $80.40 in total, less than Magentic-One's $109.83 on Haiku for 10 right.
- **Not a reproduction of Anthropic's 90.2%.** Their figure is on an internal eval with Opus 4 and Sonnet 4; this is 20 BrowseComp questions with Sonnet 4.6 and Haiku 4.5. A likely factor: the subagents here are a weaker model doing the actual searching, and on BrowseComp the searching is most of the work.
- Contamination scan: no answer-key access in any of the 267 sessions; one page reprinting a question, struck as above.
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

- **Directionally positive, not significant.** 18/20 against 14/20, p = 0.22 (paired sign-flip test). At n = 20 the smallest detectable difference is about 0.41 (see the power table below), so a 0.20 gain can't be separated from chance.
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
- **Dates:** the swarm, Magentic-One and their single agent ran in December 2026 before the corrections; Anthropic's research system and its own single agent were rerun on 2026-12-28 and 29. Each design is compared with the single agent it ran with.

### Results

Each cell is the mean score: τ-bench reward, BrowseComp correct, AssistantBench accuracy.

<!-- publish:table grid-haiku45-2026-12-16 -->
| Architecture | assistantbench | browsecomp | tau_retail |
|---|---|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.21 | 0.28 | 0.90 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | not run | not run | 0.90 |
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.33 | 0.36 | 0.70 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 0.34 | 0.50 | not run |
<!-- /publish -->

**Anthropic's research system on AssistantBench, rerun 2026-12-29:**

<!-- publish:table grid-ab-haiku45-2026-12-29 -->
| Architecture | assistantbench |
|---|---|
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.28 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.39 |
<!-- /publish -->

With answer formats equalised, it scored 0.40 against the single agent's 0.38 ([below](#assistantbench-answer-format-sensitivity-check-and-prompt-control)). Its BrowseComp rerun is [inconclusive](#browsecomp-anthropics-research-system-inconclusive) and isn't in the tables.

**Magentic-One on BrowseComp ran only the first 20 of the 50 questions.** Its team makes many model calls per question: a median of 12, with a maximum of 49, and up to 50 minutes per question. All three setups on those same 20 questions:

| Setup | Correct | Mean | 95% CI | Cost | Cost per correct |
|---|---|---|---|---|---|
| single_agent | 6/20 | 0.300 | [0.100, 0.500] | $11.35 | $1.89 |
| swarm_handoff | 5/20 | 0.250 | [0.100, 0.450] | $18.77 | $3.75 |
| dual_ledger | 10/20 | 0.500 | [0.300, 0.700] | $109.83 | $10.98 |

### Confidence intervals, paired differences and cost

The table is generated by `python benchmarks/grid_stats.py docs/results/grid-haiku45-2026-12-16.json`.

- **Intervals:** 95% percentile bootstrap, 10,000 resamples, seed 0. They are descriptive; with 20-50 questions they are approximate.
- **Diff vs single:** the paired difference from the single agent on the same questions.
- **p:** a two-sided paired sign-flip permutation test.
- **Holm p:** p corrected for the comparisons against the single agent in the same table, using Holm's method. **A difference is treated as real only if its Holm p is below 0.05.**
- **Cost:** the solver's API cost as reported by Claude Code. The simulated customer's cost is left out.

| Benchmark | Setup | n | Mean | 95% CI | Diff vs single (paired) | 95% CI of diff | p | Holm p | Cost | Cost per correct |
|---|---|---|---|---|---|---|---|---|---|---|
| tau_retail | single_agent | 20 | 0.900 | [0.750, 1.000] | — | — | — | — | $3.77 | $0.21 |
| tau_retail | orchestrator_workers | 20 | 0.900 | [0.750, 1.000] | +0.000 (n=20) | [+0.000, +0.000] | 1.000 | 1.000 | $4.75 | $0.26 |
| tau_retail | swarm_handoff | 20 | 0.700 | [0.500, 0.900] | -0.200 (n=20) | [-0.400, -0.050] | 0.124 | 0.498 | $4.47 | $0.32 |
| browsecomp | single_agent | 50 | 0.280 | [0.160, 0.400] | — | — | — | — | $34.89 | $2.49 |
| browsecomp | swarm_handoff | 50 | 0.360 | [0.240, 0.500] | +0.080 (n=50) | [-0.060, +0.220] | 0.424 | 0.848 | $50.28 | $2.79 |
| browsecomp | dual_ledger | 20 | 0.500 | [0.300, 0.700] | +0.200 (n=20) | [+0.050, +0.400] | 0.125 | 0.498 | $109.83 | $10.98 |
| assistantbench | single_agent | 33 | 0.208 | [0.102, 0.328] | — | — | — | — | $9.64 | $1.40 |
| assistantbench | swarm_handoff | 33 | 0.328 | [0.203, 0.459] | +0.120 (n=33) | [+0.022, +0.225] | 0.030 | 0.181 | $17.25 | $1.59 |
| assistantbench | dual_ledger | 33 | 0.341 | [0.220, 0.465] | +0.132 (n=33) | [+0.013, +0.247] | 0.035 | 0.181 | $43.75 | $3.89 |

The rerun of Anthropic's research system on AssistantBench, on its own:

| Benchmark | Setup | n | Mean | 95% CI | Diff vs single (paired) | 95% CI of diff | p | Holm p | Cost | Cost per correct |
|---|---|---|---|---|---|---|---|---|---|---|
| assistantbench | single_agent | 33 | 0.279 | [0.159, 0.413] | — | — | — | — | $8.20 | $0.89 |
| assistantbench | orchestrator_workers | 33 | 0.389 | [0.260, 0.522] | +0.110 (n=33) | [-0.018, +0.240] | 0.113 | 0.113 | $16.71 | $1.30 |

On AssistantBench, "cost per correct" divides the cost by the summed accuracy score, which includes partial credit.

### What it shows

- **No difference survives the correction for multiple comparisons.**
  - **AssistantBench, raw answers:** Magentic-One scored +0.132 and OpenAI's research swarm +0.120 above the single agent (Holm p = 0.18 for both). Most of that is answer formatting, and it shrinks to +0.04 and 0.00 once formats are equalised.
  - **Magentic-One on BrowseComp,** on its 20 questions: 10 correct against the single agent's 6 (p = 0.13, 0.50 after correction).
  - **OpenAI's customer-service swarm on τ-bench:** 14/20 against the single agent's 18/20 (p = 0.12, 0.50 after).
  - **Anthropic's design on τ-bench** tied at 18/20.
- **An earlier version of this page reported one significant result** (Magentic-One on AssistantBench's raw answers). It didn't survive finding more leaked answers.
- **The same agent varies a lot between runs.** The single agent got 14 of the 50 BrowseComp questions in the first run and 21 in the rerun. That is a gap of 0.14, larger than several of the gaps between designs here (paired p = 0.17).
- **Cost:** on BrowseComp and AssistantBench, multi-agent runs cost 1.4-10× as much, and the single agent had the lowest cost per correct answer. On τ-bench, Anthropic's design cost 1.3× and the customer-service swarm 1.2× the single agent.

### BrowseComp: Anthropic's research system, inconclusive

The rerun scored **14/50 against the single agent's 21/50** (paired p = 0.065), at 5.1 times the cost ($198.69 against $38.65). It is left out of the main tables because the setup wasn't even.

Claude Code's web search has a standard and a more thorough "extended" mode. Claude Code's own instructions told the single agent and the lead to use the extended mode for hard questions, but its subagents don't get that instruction, and we didn't notice.

| Agent | Searches in extended mode |
|---|---|
| Single agent | 768 of 1,191 (64%) |
| Lead | 128 of 179 (72%) |
| Subagents, who made 97% of the team's searches | 320 of 5,770 (6%) |

This may explain the loss, or it may not: on the nine questions only the single agent got right, the answer never surfaced in any subagent's results on six, and was found but then lost on three. Only another run with equal instructions could tell, and none is planned. The same gap exists on AssistantBench (30% against 6%), where the two scored about the same. Raw data: [grid-bc-uneven-search-haiku45-2026-12-29.json](results/grid-bc-uneven-search-haiku45-2026-12-29.json).

### AssistantBench: answer-format sensitivity check and prompt control

**Prompt control.** The reviewer-requested control is one agent given the OpenAI swarm's Research-agent instructions and tools (web search, fetch, shell), with no handoffs and no multi-agent framing ([`ab_run.py`](../benchmarks/assistantbench/ab_run.py), `single_agent_research_prompt`). The swarm's Research agent never handed off, so this separates its prompt from its structure. On the raw answers it scored 0.14, below both the single agent (0.21) and the swarm (0.33).

**Why: answer format.** AssistantBench's official scorer compares the answer text with the gold answer, so a correct answer inside prose scores lower than the same answer given bare. Every setup was told to answer "with only the final answer, with no explanation", but they complied very differently:

| Setup | Median answer length | Answers over 100 characters |
|---|---|---|
| single_agent | 483 characters | 28 of 33 |
| prompt control | 524 | 28 |
| swarm_handoff | 8 | 2 |
| dual_ledger | 19 | 2 |

The swarm's handoff framing tells the replying agent its reply "goes directly to the user ... in exactly the format the task asks for", and Magentic-One ends with a final-answer step. The two plain single agents run on Claude Code's default system prompt and answered in prose.

**Sensitivity check.** Every setup's saved answer was passed through the same extraction call before official scoring: Haiku 4.5, no tools, shown only the question and the response, and told not to add, correct or complete anything ([`ab_extract.py`](../benchmarks/assistantbench/ab_extract.py)). In the first runs, every changed single-agent score was checked by hand: each extracted answer appears in the original response. Contaminated answers stay scored as wrong.

| Setup | Raw answers | After extraction | Diff vs single after extraction (paired) | 95% CI | p | Holm p | Cost per correct |
|---|---|---|---|---|---|---|---|
| single_agent | 0.208 | 0.325 | — | — | — | — | $0.90 |
| prompt control | 0.140 | 0.367 | +0.043 | [-0.079, +0.164] | 0.498 | 1.000 | $1.26 |
| swarm_handoff | 0.328 | 0.328 | +0.004 | [-0.095, +0.095] | 0.944 | 1.000 | $1.59 |
| dual_ledger | 0.341 | 0.368 | +0.043 | [-0.087, +0.163] | 0.514 | 1.000 | $3.61 |
| *rerun:* single_agent | 0.279 | 0.381 | — | — | — | — | $0.65 |
| *rerun:* orchestrator_workers | 0.389 | 0.403 | +0.022 | [-0.087, +0.133] | 0.709 | 0.709 | $1.26 |

**What it means:**
- Most of the raw multi-agent advantage on AssistantBench was answer formatting. After extraction, every design is within 0.05 of its single agent.
- The swarm's raw gain was its prompt and answer framing, not teamwork: it never handed off, and after extraction it scores the same as the single agent.
- The raw results stay as the primary, pre-specified scoring; this check is reported because it changes the conclusion. Raw data: [grid-ab-control-haiku45-2026-12-23.json](results/grid-ab-control-haiku45-2026-12-23.json), [grid-ab-extracted-haiku45-2026-12-23.json](results/grid-ab-extracted-haiku45-2026-12-23.json), [grid-ab-extracted-haiku45-2026-12-29.json](results/grid-ab-extracted-haiku45-2026-12-29.json).
- BrowseComp is graded by an LLM judge that extracts the answer, τ-bench checks the final database state, and GPQA reads the "Answer: X" line, so this formatting effect is specific to AssistantBench.

### What the agents actually did

- **The research swarm never handed off on the web benchmarks.** The Research agent answered every BrowseComp (50/50) and AssistantBench (33/33) question itself, without transferring to the Planning or Report-writing agent. Any difference from the single agent therefore comes from its prompt and setup, not from handoffs.
- **Anthropic's research system delegated on every web question in the rerun:**
  - **BrowseComp:** 323 subagents over 50 questions, a median of 4 (1 to 21). 14 questions used exactly one. They mostly ran one after another: 167 of 230 batches held a single subagent, against the source's "3-5 subagents in parallel".
  - **AssistantBench:** 36 subagents over 33 questions; 31 questions used exactly one.
  - **τ-bench:** 1 subagent in 20 conversations.
- **Magentic-One used its whole team:**
  - **BrowseComp (20 questions):** the Orchestrator chose WebSurfer 96 times, Coder 15 and ComputerTerminal 6. It re-planned after a stall 12 times, and ended satisfied on 18 questions.
  - **AssistantBench (33 questions):** WebSurfer was chosen 76 times, Coder 31 and ComputerTerminal 26.
- **Magentic-One on τ-bench was dropped.** Its first conversation ran for 3 hours and 25 store actions without finishing. Its agents invented user IDs (`user_id_123456`) instead of looking them up, and repeated lookups. They also sent the Orchestrator's internal text ("[Orchestrator] …") to the customer. Magentic-One was designed for web and file tasks, not for a live conversation with a customer, so it has no τ-bench score.

### Limitations

- **Small samples, one run each:** 20 τ-bench tasks, 50 BrowseComp questions (20 for Magentic-One) and 33 AssistantBench questions. The table gives the smallest difference from the single agent that each sample could reliably detect: 80% power, two-sided α = 0.05, at the single agent's score, using the unpaired normal approximation with equal variances. Pairing on the same questions lowers these numbers somewhat, and the Holm correction raises them. Real effects smaller than this would usually be missed, so "no significant difference" here means "no large difference", not "no difference".

  | Benchmark | Questions | Single-agent score | Detectable difference |
  |---|---|---|---|
  | τ-bench retail | 20 | 0.90 | about 0.27 |
  | BrowseComp | 50 | 0.28 | about 0.25 |
  | BrowseComp, first 20 | 20 | 0.30 | about 0.41 |
  | AssistantBench | 33 | 0.21 | about 0.28 |
  | GPQA Diamond, first 20 | 20 | 0.70 | about 0.41 |

- **Three of nine architectures.** This section covers three designs. The other six are in the SWE-bench and GPQA sections above.
- **Magentic-One's stall counter:** the runs use the rule in the original code, where the count never goes down until a re-plan. Microsoft's later versions lower it by one on each step that makes progress, so they re-plan less. It could only matter in runs that re-planned: 1 of 33 on AssistantBench and 5 of 20 on BrowseComp.
- **One weak model for every role.** The original systems used stronger models, and often mixed them:
  - Anthropic reported an Opus 4 lead with Sonnet 4 subagents.
  - Magentic-One used GPT-4o, and o1-preview in one variant.

  These results answer "what does the design add when every agent is the same small model?" They don't replicate the published numbers.
- **Code execution differs on BrowseComp.** There, the single agent and Anthropic's design had web search and fetch only. The swarm's research agent (Bash) and Magentic-One (Coder and ComputerTerminal) could also run code. Part of Magentic-One's and the swarm's BrowseComp scores may come from that, not from their structure. On AssistantBench, the single agent, the swarm and Magentic-One could run code; Anthropic's design could not. In the rerun the single agent never used it.
- **Answer keys and web contamination.** Agents with a shell ran on the machine that also held the benchmark files, with permissions skipped. Every saved transcript of every published run was searched for access to answer files or the benchmark folder: no solving agent read, listed or searched for one. The dropped Magentic-One τ-bench attempt did browse the τ-bench folder; it has no published score. 
- **Leaked answers on the web.** Some public pages reprint benchmark questions with their answers. The rule, fixed before the reruns were scored: a question counts as wrong for a setup if such a page appeared in its search results, whether or not the agent used it. Every published web run was scanned again with the full list. Each case is marked `"contaminated"` in the grid files, with its reason:

  | Page | Questions struck |
  |---|---|
  | A paper that reprints BrowseComp questions (arXiv 2510.18939) | `bc00`, for every setup with Haiku 4.5 |
  | AssistantBench's dataset page, or judgment files based on it | first runs: single agent 1, swarm 2, Magentic-One 1; rerun: single agent 2 |
  | The `Who_and_When` dataset, which reprints AssistantBench questions | first runs: single agent 4, prompt control 4, swarm 2, Magentic-One 3; rerun: single agent 1, Anthropic's design 2 |

  Several of these answers were already wrong. On BrowseComp, pages holding question `bc06`'s text, but no answer that we found, also appeared; it isn't struck. A list of blocked domains would prevent this in future runs.
- **System prompts differ by design, and the single agent's is Claude Code's default.** The single agent runs with Claude Code's own system prompt, a general-purpose agentic prompt. Each multi-agent setup runs with its authors' published prompts instead. So a difference between a design and the single agent is the design *plus* its prompts, not the structure alone. A single agent given the swarm's prompt isolates the structure; see [the prompt control](#assistantbench-answer-format-sensitivity-check-and-prompt-control).
- **BrowseComp grading.** simple-evals counts a judge reply with no parsable `correct: yes|no` as wrong. Here such a question is left ungraded, and `build_grid.py` refuses to publish the cell. None occurred: every published answer had a parsable verdict.
- **Magentic-One's WebSurfer isn't a real browser.** It uses WebSearch and WebFetch, not Chromium with screenshots and clicking, and can take several steps each time it is called. If the Orchestrator's ledger reply can't be read, we retry 3 times, not 10 as in Microsoft's code.
- **OpenAI's swarms share messages, not tool results.** After a handoff, the next agent sees the conversation but not the earlier agent's tool calls. In OpenAI's library it sees everything.
- **AssistantBench** uses the public dev set, because test-set answers are hidden.
- **Magentic-One on BrowseComp** covers the first 20 of the 50 sampled questions, to keep its cost and run time manageable. The table above compares every setup on those same 20.
- **Re-runs:** some runs were interrupted by usage limits, the laptop sleeping or memory pressure. Interrupted and errored results were meant to be set aside and re-run from scratch, but five were missed and scored in the first runs. All five have been [rerun](#what-was-rerun-and-why-28-29-december-2026). `benchmarks/build_grid.py` refuses to publish a cell containing any failed call, error result or usage-limit message, and it recomputes every score from the raw outputs.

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
| BrowseComp | Opus 5.5 16/18 graded, on the first 20 of the sample (see the notes in the calibration file); Haiku 4.5 15/50 before leaked answers were struck | Yes, on Haiku 4.5 |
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
