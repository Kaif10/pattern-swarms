# Results

Results on published benchmarks, each with its official data, prompt format and scorer.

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
