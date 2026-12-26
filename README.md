# Pattern Swarms

A learning guide to nine multi-agent architectures that labs and companies have built and published, each reimplemented from its primary source, plus a single-agent baseline. The repo has two parts:

- **Published-benchmark results:** all nine architectures compared with a single agent, each on at least one public benchmark: τ-bench retail, BrowseComp, AssistantBench, GPQA Diamond or SWE-bench Verified. Every agent runs on Claude Haiku 4.5 except in one model-mix experiment, and each benchmark uses its official scorer. See [the results below](#results-on-published-benchmarks-2026-12-16).
- **A learning harness:** all nine architectures implemented on one offline harness, with ten generated task families and deterministic graders, for studying how each design works.

> [!NOTE]
> **Latest results (2026-12-26):** a single agent vs the five coding designs on 20 SWE-bench Verified tasks, scored with the official harness. The single agent fixed 14; the teams fixed 14 to 16, with no significant difference. See [below](#the-five-coding-designs-on-swe-bench-verified-2026-12-26) and [docs/RESULTS.md](docs/RESULTS.md).

Each architecture has its own folder, `patterns/<name>/`. Inside you'll find `pattern.py` (the implementation) and `SOURCE.md`, which traces every mechanism to a quote from the source and records every deviation. There is also a `README.md` (a learning guide with diagrams and an animated walkthrough) and `storyboard.py`, which produces the animation.

<table>
<tr>
<td align="center"><a href="patterns/orchestrator_workers/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/orchestrator_workers/assets/run-dark.gif"><img alt="Animated walkthrough of orchestrator_workers" src="patterns/orchestrator_workers/assets/run-light.gif" width="280"></picture></a><br/><b>orchestrator_workers</b><br/>Anthropic</td>
<td align="center"><a href="patterns/recursive_planners/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/recursive_planners/assets/run-dark.gif"><img alt="Animated walkthrough of recursive_planners" src="patterns/recursive_planners/assets/run-light.gif" width="280"></picture></a><br/><b>recursive_planners</b><br/>Cursor</td>
<td align="center"><a href="patterns/claim_board/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/claim_board/assets/run-dark.gif"><img alt="Animated walkthrough of claim_board" src="patterns/claim_board/assets/run-light.gif" width="280"></picture></a><br/><b>claim_board</b><br/>Carlini, Anthropic</td>
</tr>
<tr>
<td align="center"><a href="patterns/dual_ledger/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/dual_ledger/assets/run-dark.gif"><img alt="Animated walkthrough of dual_ledger" src="patterns/dual_ledger/assets/run-light.gif" width="280"></picture></a><br/><b>dual_ledger</b><br/>Microsoft Research</td>
<td align="center"><a href="patterns/tournament_evolution/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/tournament_evolution/assets/run-dark.gif"><img alt="Animated walkthrough of tournament_evolution" src="patterns/tournament_evolution/assets/run-light.gif" width="280"></picture></a><br/><b>tournament_evolution</b><br/>Google</td>
<td align="center"><a href="patterns/agent_teams/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/agent_teams/assets/run-dark.gif"><img alt="Animated walkthrough of agent_teams" src="patterns/agent_teams/assets/run-light.gif" width="280"></picture></a><br/><b>agent_teams</b><br/>Anthropic, Claude Code</td>
</tr>
<tr>
<td align="center"><a href="patterns/planner_generator_evaluator/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/planner_generator_evaluator/assets/run-dark.gif"><img alt="Animated walkthrough of planner_generator_evaluator" src="patterns/planner_generator_evaluator/assets/run-light.gif" width="280"></picture></a><br/><b>planner_generator_evaluator</b><br/>Anthropic</td>
<td align="center"><a href="patterns/single_writer_reviewer/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/single_writer_reviewer/assets/run-dark.gif"><img alt="Animated walkthrough of single_writer_reviewer" src="patterns/single_writer_reviewer/assets/run-light.gif" width="280"></picture></a><br/><b>single_writer_reviewer</b><br/>Cognition</td>
<td align="center"><a href="patterns/swarm_handoff/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/swarm_handoff/assets/run-dark.gif"><img alt="Animated walkthrough of swarm_handoff" src="patterns/swarm_handoff/assets/run-light.gif" width="280"></picture></a><br/><b>swarm_handoff</b><br/>OpenAI</td>
</tr>
</table>

> [!TIP]
> **Interactive explorer.** [`docs/explorer/index.html`](docs/explorer/index.html) plays every walkthrough step by step, with play and pause controls, clickable agents and a side-by-side compare view. GitHub can't run it inside a README, so download the file and open it in a browser, or run `uv run python -m http.server -d docs/explorer`. It is built from the same storyboards as the animations; see [docs/explorer/README.md](docs/explorer/README.md).

## Results on published benchmarks (2026-12-16)

A single agent against three of the nine architectures: Anthropic's research system (`orchestrator_workers`), OpenAI's Swarm (`swarm_handoff`) and Microsoft's Magentic-One (`dual_ledger`). Google's co-scientist (GPQA Diamond) and the five coding designs (SWE-bench Verified) are below.

- **Model:** every solving agent is Claude Haiku 4.5, so the designs differ only in structure, prompts and per-agent tools. τ-bench's simulated customer (Sonnet 5.5) and BrowseComp's grader (Sonnet 4.6) are the same for every setup.
- **Benchmarks:** τ-bench retail (20 tasks), BrowseComp (50 questions; Magentic-One ran the first 20) and AssistantBench (33 dev-set questions).
- **Scoring:** each benchmark's official data and scorer.

<!-- publish:table grid-haiku45-2026-12-16 -->
| Architecture | assistantbench | browsecomp | tau_retail |
|---|---|---|---|
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.22 | 0.30 | 0.85 |
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | 0.36 | 0.34 | 0.85 |
| [swarm_handoff](patterns/swarm_handoff/README.md) | 0.37 | 0.38 | 0.50 |
| [dual_ledger](patterns/dual_ledger/README.md) | 0.38 | 0.55 | not run |
<!-- /publish -->

Magentic-One's BrowseComp score (0.55) covers the first 20 questions only. On those same 20, the single agent scored 0.35, Anthropic's research system 0.30 and the swarm 0.30.

**What it shows:**
- **No difference holds up once answer formatting is equalised.** On the raw answers, Magentic-One beat the single agent on AssistantBench (0.38 against 0.22, Holm p = 0.011). But AssistantBench's scorer compares answer text, and the single agent wrapped its answers in prose on 28 of 33 questions while the multi-agent setups mostly answered bare. When every setup's answer goes through the same extraction step before scoring, the single agent rises to 0.34, and no setup differs from it significantly (Magentic-One 0.41, Holm p = 0.57). See [the sensitivity check](docs/RESULTS.md#assistantbench-answer-format-sensitivity-check-and-prompt-control).
- **The swarm's AssistantBench gain was its prompt and answer format, not teamwork.** Its Research agent never handed off. One agent with the same prompt and tools and no swarm scored 0.38 after extraction, the same as the swarm's 0.37.
- **Other differences are suggestive, not established at this sample size:**
  - Magentic-One on BrowseComp (11 against 7 of 20). BrowseComp is graded by an LLM judge that extracts the answer, so formatting matters much less there.
  - OpenAI's customer-service swarm, which did worse on τ-bench (10 against 17 of 20).
- **Contamination:** three AssistantBench answers (one from the single agent, two from the swarm) came from AssistantBench's own dataset page on Hugging Face, which agents reached through web search. They are scored as wrong. No agent in a published run opened an answer-key file.
- **Cost:** on BrowseComp and AssistantBench, multi-agent runs cost 1.4-10× more, and the single agent had the lowest or near-lowest cost per correct answer. τ-bench costs weren't recorded.
- **Tool caveat:** on BrowseComp, the single agent and Anthropic's design had web search and fetch but no code execution, while the swarm's research agent and Magentic-One could also run code. On AssistantBench, every setup could run code.
- **Behaviour:** the research swarm never handed off, while Anthropic's lead did delegate on BrowseComp.

Confidence intervals, costs, agent behaviour, limitations and reproduction: [docs/RESULTS.md](docs/RESULTS.md).

### Anthropic's published model mix on BrowseComp (2026-12-23)

Anthropic reported its research system with a stronger lead than its subagents (Opus 4 lead, Sonnet 4 subagents) against a single agent on the lead's model. The same shape was run here on the first 20 BrowseComp questions: a Sonnet 4.6 lead with Haiku 4.5 subagents, against a single Sonnet 4.6 agent.

- **Single Sonnet agent 17/20, Anthropic's design 12/20** (paired p = 0.062). The lead delegated on every question, so the mix didn't help here and trended worse.
- **The model mattered more than the architecture:** the single agent went from 7/20 on Haiku to 17/20 on Sonnet. Details: [docs/RESULTS.md](docs/RESULTS.md#browsecomp-with-anthropics-published-model-mix-2026-12-23).

### Google's AI co-scientist on GPQA Diamond (2026-12-23)

Google reported its co-scientist design on GPQA Diamond, so it was run there: the repo's own `tournament_evolution` code, unchanged on the harness, against the single agent on the same harness. Every agent is Haiku 4.5.

<!-- publish:table grid-gpqa-haiku45-2026-12-23 compact -->
| Architecture | gpqa_diamond |
|---|---|
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.62 |
| [tournament_evolution](patterns/tournament_evolution/README.md) | 0.90 |
<!-- /publish -->

- **Same 20 questions:** the table compares the single agent on all 40 with the co-scientist on the first 20. On those same 20: co-scientist 18/20, single agent 14/20 (paired p = 0.22). That's directionally positive but not significant at this size.
- **Cost:** about 60× more ($7.80 against $0.13 a question; a median of 118 model calls and 68 minutes per question).
- **No contamination found** in any run. Details: [docs/RESULTS.md](docs/RESULTS.md#gpqa-diamond-googles-ai-co-scientist-2026-12-23).

### The five coding designs on SWE-bench Verified (2026-12-26)

None of these five designs' authors published a benchmark score, so SWE-bench Verified is this repo's choice: 20 real GitHub issues, each design's own `pattern.py` on the harness, every agent Haiku 4.5, scored with the official harness.

<!-- publish:table grid-swebench-haiku45-2026-12-26 compact -->
| Architecture | swebench_verified |
|---|---|
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.70 |
| [single_writer_reviewer](patterns/single_writer_reviewer/README.md) | 0.80 |
| [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md) | 0.75 |
| [agent_teams](patterns/agent_teams/README.md) | 0.70 |
| [recursive_planners](patterns/recursive_planners/README.md) | 0.80 |
| [claim_board](patterns/claim_board/README.md) | 0.80 |
<!-- /publish -->

- **No significant difference.** The single agent fixed 14 of 20 and the teams 14 to 16 (every Holm p = 1.0). Eleven tasks were fixed by all six setups and three by none, so only six tasks separate them.
- **Cost varied far more than accuracy:** from $1.90 a task (single agent, writer + reviewer) to $14.43 (claim board).
- **The tasks are short.** Several of these designs were built for projects lasting days. This says little about how they do there. Details: [docs/RESULTS.md](docs/RESULTS.md#swe-bench-verified-the-five-coding-designs-2026-12-26).

## The architectures

How architectures were chosen: a lab, company or engineer built it, used it on real work, and published how it works. The baseline is [`single_agent`](patterns/single_agent/README.md), one agent in a tool loop with the four workspace tools. Every architecture is measured against it on the same task instances.

| Architecture | Built by | Core idea | Who decides the split of work | How agents communicate | Parallel? | Published evidence |
|---|---|---|---|---|---|---|
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | Anthropic | A lead plans, saves the plan to memory, runs subagents with structured briefs, synthesises their condensed reports and writes the answer itself | The lead | Briefs and reports through the lead; a shared directory | Yes | Internal research eval results |
| [recursive_planners](patterns/recursive_planners/README.md) | Cursor | Planners own a scope and never code; isolated workers do one task each; every handoff goes back to the planner that asked, which can plan again. No judge | Planners and recursive subplanners | Handoffs from worker to requesting planner; a shared git repo, one clone per agent | Yes | Case study: a web browser |
| [claim_board](patterns/claim_board/README.md) | Nicholas Carlini, Anthropic | Identical agents with no leader, restarted in a loop with fresh git clones, claim work by pushing lock files and merge each other's changes | Each agent picks its own work | Git: lock files, notes and merges in a shared repo | Yes, 4 loops | Case study: a Rust C compiler that builds Linux 6.9 |
| [dual_ledger](patterns/dual_ledger/README.md) | Microsoft Research | An Orchestrator keeps a task ledger and a five-question progress ledger, picks one specialist per step, and re-plans and clears contexts when the team stalls | The Orchestrator, at every step | One shared conversation thread | No | Benchmark results (GAIA, AssistantBench, WebArena) and ablations |
| [tournament_evolution](patterns/tournament_evolution/README.md) | Google Research and Google DeepMind | A population of whole candidate solutions is reviewed, ranked in an Elo tournament and evolved; the highest Elo wins | No split: each candidate attempts the whole task; fixed supervisor code schedules the agents | State held by the supervisor (population, Elo, meta-review feedback added to prompts); one forked workspace per candidate | Yes, within each step | Benchmark (GPQA diamond), compute scaling, ablations, expert evaluations |
| [agent_teams](patterns/agent_teams/README.md) | Anthropic (Claude Code, experimental) | A lead spawns teammates who share a task list with dependencies, claim tasks under a lock and message each other directly | The lead creates tasks; teammates claim them | Task list, direct messages, a shared directory | Yes | None: design guidance only |
| [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md) | Anthropic | A planner writes an ambitious spec, a generator builds all of it in one session, and a sceptical evaluator scores each criterion against a hard threshold, sending failures back | The planner writes the spec; one generator builds it | Files: spec, build handoff, QA report | No | Case studies (app builds); no quantitative scores |
| [single_writer_reviewer](patterns/single_writer_reviewer/README.md) | Cognition | One writer makes every change; read-only helpers answer questions; a clean-context reviewer sees only the diff; the writer filters the findings | The writer; other agents never write | Questions and answers; the diff to the reviewer; findings back | No | Production statistics for the reviewer |
| [swarm_handoff](patterns/swarm_handoff/README.md) | OpenAI (benchmarked by LangChain) | No supervisor: the active agent hands the whole conversation to another by calling `transfer_to_<agent>`; the one that replies without handing off answers | The active agent chooses who goes next | One shared conversation | No | Third-party benchmark (charts only) |

## How they relate

Each architecture appears once below, grouped by its main trait. The groups come from the comparisons each README draws in its "What makes it different" section. For example, `single_writer_reviewer` says it and `planner_generator_evaluator` "both pair one builder with a separate checker in a loop". `claim_board` and `swarm_handoff` both describe themselves as having no leader. `planner_generator_evaluator` also has a planner, but it sits under its checking loop because that loop decides whether another build happens. Dashed lines mark contrasts the READMEs draw directly.

```mermaid
flowchart TD
    subgraph BASE["Baseline"]
        SA["single_agent<br/>one agent, one tool loop"]
    end
    subgraph LEAD["A lead or planner splits the work"]
        OW["orchestrator_workers<br/>lead briefs parallel subagents"]
        AT["agent_teams<br/>lead plus teammates, shared task list"]
        RP["recursive_planners<br/>planners, isolated workers, handoffs"]
        DL["dual_ledger<br/>orchestrator picks one specialist per step"]
    end
    subgraph FLAT["No leader"]
        CB["claim_board<br/>parallel agents, git lock files"]
        SH["swarm_handoff<br/>one active agent passes the conversation"]
    end
    subgraph CHECK["One builder, a separate checker"]
        SWR["single_writer_reviewer<br/>clean-context reviewer of the diff"]
        PGE["planner_generator_evaluator<br/>evaluator scores against a threshold"]
    end
    subgraph POP["Competing whole solutions"]
        TE["tournament_evolution<br/>Elo tournament and evolution"]
    end
    CB -.-|"Cursor tried a flat, lock-based shape first and moved away from it"| RP
    OW -.-|"LangChain compared supervisor and swarm"| SH
    SWR -.-|"argues against parallel writers"| OW
    PGE -.-|"absolute threshold versus pairwise ranking"| TE
```

Main contrasts the READMEs draw:

- **Leaderless success versus leaderless failure.** Carlini reports a leaderless swarm of 16 agents building a C compiler. Cursor reports that its own first attempt, equal-status agents claiming tasks through a shared file with locks, did not scale: "Twenty agents would slow down to the effective throughput of two or three". Cursor replaced it with planners and workers. `claim_board` and `recursive_planners` implement both shapes.
- **Parallel writers or one writer.** `orchestrator_workers`, `agent_teams`, `recursive_planners` and `claim_board` let several agents change files at once. Cognition argues "Actions carry implicit decisions, and conflicting decisions carry bad results" and keeps writes single-threaded. Anthropic's research-system post also says "most coding tasks involve fewer truly parallelizable tasks than research".
- **What crosses between agents.** In `swarm_handoff` the entire conversation crosses each handoff unchanged. In `orchestrator_workers` only a brief goes out and a condensed report comes back. In `single_writer_reviewer` the reviewer is deliberately given none of the writer's context, only the diff.
- **How work is judged.** `planner_generator_evaluator` scores each criterion against a fixed threshold. `tournament_evolution` ranks candidates against each other in head-to-head matches. In `dual_ledger` the Orchestrator judges its own team's progress through the ledger questions, with no separate verifier.
- **Fresh starts.** `recursive_planners` gives every task a fresh worker, while its planners keep their context for the whole run. `dual_ledger` clears every agent's context after a re-plan but keeps an updated fact sheet. `claim_board` sessions start from a fresh clone, so the repo is the only memory.

## Reading order

A suggested path if you are new to multi-agent systems:

1. [single_agent](patterns/single_agent/README.md): the reference point. Every other design adds something to this loop.
2. [orchestrator_workers](patterns/orchestrator_workers/README.md): the lead-and-subagents shape, and the idea of separate contexts that report back in condensed form.
3. [agent_teams](patterns/agent_teams/README.md): the same lead, but teammates keep running, share a task list and message each other.
4. [single_writer_reviewer](patterns/single_writer_reviewer/README.md): the argument against parallel writers, and what extra agents can add without writing.
5. [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md): building and judging done by separate agents, with a fixed pass threshold.
6. [dual_ledger](patterns/dual_ledger/README.md): explicit planning records, stall detection and re-planning, with one specialist acting per step.
7. [swarm_handoff](patterns/swarm_handoff/README.md): no supervisor. Control passes between agents along with the full history.
8. [claim_board](patterns/claim_board/README.md): no leader with agents running in parallel. Git provides the mutual exclusion.
9. [recursive_planners](patterns/recursive_planners/README.md): read right after claim_board. It is Cursor's account of why the flat shape failed for them and the hierarchy they ended up with.
10. [tournament_evolution](patterns/tournament_evolution/README.md): a different idea altogether. The agents produce competing whole solutions, and one is selected rather than merged.

## How the learning harness works

This section describes the offline harness used for the generated task families. The published-benchmark results above don't use it: they run each agent as a Claude Code session with each benchmark's own tools and scorer. Their setup is in [docs/RESULTS.md](docs/RESULTS.md#setup).

Patterns are built only from the harness's pieces in [`src/swarmbench/core.py`](src/swarmbench/core.py): a `Context` that holds the budget, usage counters and trace, and `Agent`, a tool loop with a fresh context. As a result, differences in scores come from the architecture rather than from differing plumbing.

```mermaid
flowchart TD
    GEN["Task generator<br/>family, seed, difficulty"] --> WS["Workspace<br/>initial files"]
    GEN --> PROMPT["Task prompt only"]
    PROMPT --> PAT["Pattern<br/>pattern.py run"]
    PAT --> CTX["Context"]
    CTX --> AG["Agents<br/>tool loop, fresh context each"]
    AG --> MODEL["Model<br/>one model, one effort level"]
    AG --> TOOLS["Tools<br/>list, read, write files, run Python<br/>plus coordination tools"]
    TOOLS --> WS
    CTX --> BUD["Token budget<br/>hard cap per run"]
    CTX --> TR["trace.jsonl<br/>every model and tool call"]
    PAT --> ANS["Final answer"]
    ANS --> GR["Deterministic grader<br/>hidden tests, exact answers, simulator"]
    WS --> GR
    GR --> RES["results.jsonl"]
    RES --> LB["Leaderboard<br/>swarmbench report"]
```

**Fairness rules for the learning harness** (from [`docs/PLAN.md`](docs/PLAN.md), enforced in code):

1. One model and one effort level for every agent in every pattern. `Context.complete` is the only path to the model.
2. The same four workspace tools (`list_files`, `read_file`, `write_file`, `run_python`), or a subset. Patterns may add coordination tools only (delegate, handoff, task list, mailbox, git sync).
3. The same token cap per run, counted from actual usage. A run that exceeds it is stopped and graded on what is in the workspace.
4. No model fallback: a refused request is recorded, not served by another model.
5. Deterministic grading: hidden tests, exact answers or a simulator. No LLM decides a score.
6. Patterns see only the task prompt, never the grader or the reference solution.
7. Plain, comparable prompts: shared role prompts live in `helpers.py`, and no pattern gets task-specific hints.

Known gaps listed in the plan: prompts were written once by hand and not tuned per pattern. There is also no "same tokens, no teamwork" comparison, such as sampling the single agent several times.

**Task families.** Each family takes a seed (a different instance) and a difficulty from 1 to 3. Every grader is tested: the reference solution must score 1.0 and an empty attempt must score below 1.0.

| Family | What it tests | Splits into parallel parts? | Strictly sequential? | Grading |
|---|---|---|---|---|
| `code_impl` | Write a module from a spec | No | Partly | Hidden tests, fraction passed |
| `bug_hunt` | Find and fix injected bugs across files | Yes, per bug | No | Hidden tests, fraction passed |
| `multi_doc` | Multi-hop questions over many memos with planted distractors | Yes, per question and document | No | Fraction of answers correct |
| `data_analysis` | Join, filter and aggregate messy CSVs | Yes, per question | No | Fraction of answers correct |
| `logic_grid` | Ordering puzzle with a unique solution | No | No | Exact match |
| `scheduling` | Schedule dependent jobs to minimise makespan | No | No | Reference makespan ÷ achieved, 0 if invalid |
| `crafting` | Long recipe-chain plan under tight resources | No | Yes | Simulated plan, pass or fail |

**Metrics** reported per pattern by `swarmbench report`:

| Metric | Meaning |
|---|---|
| score ± interval | Mean of per-family means, with a 95% interval over task instances |
| Δ vs single_agent | Paired difference against the baseline on the same instances |
| worst family | Lowest per-family mean, the check on generalisation |
| solved, pass^k | Share of perfect runs; share of instances solved on every repeat |
| tokens/run, × baseline tokens | Absolute cost and coordination overhead |
| score per 100k tokens | Cost-normalised quality |
| $/run, sec/run, calls, agents | Cost, latency, team size actually used |
| failed | Runs that errored or hit the token cap |

The protocol (pilot, main run, budget sweep) and the phases still to do are in [`docs/PLAN.md`](docs/PLAN.md).

## Running it

Requirements: Python 3.11+, [uv](https://docs.astral.sh/uv/) and git. Git is needed because `claim_board` uses it internally.

```bash
uv sync
uv run pytest              # offline, no API calls
uv run swarmbench list     # patterns and task families
```

**Free offline run** with a stub model. It checks the plumbing only, so the scores mean nothing:

```bash
uv run swarmbench run --llm fake --patterns all --tasks all
```

**Real run with OpenAI.** The key is read from `OPENAI_API_KEY` or from a git-ignored `.env` file in the repo root (`OPENAI_API_KEY=...`). `--llm openai` must be passed explicitly, because the default backend is `anthropic`. The default OpenAI model is `gpt-5-nano`. `--service-tier flex` is half price but slower and may be briefly unavailable. `--max-cost` is a hard USD cap for the whole session: no call is made that could exceed it. The command asks for confirmation before spending; pass `--yes` to skip the prompt.

```bash
# one pattern on one task family, as in each pattern's README
uv run swarmbench run --llm openai --patterns orchestrator_workers --tasks logic_grid --max-cost 0.02

# every pattern once on one task, under a 12-cent hard cap
uv run swarmbench run --llm openai --service-tier flex --effort low --max-cost 0.12 --budget 300000 --patterns all --tasks logic_grid --seeds 0 --difficulty 1
```

**Anthropic.** Use `--llm anthropic` (the default). Credentials come from `ANTHROPIC_API_KEY` or an `ant auth login` profile. The default model is `claude-opus-5-5` at `medium` effort. `--max-cost` is not supported with this backend.

**Claude Code.** Use `--llm claude-code` to run on a Claude Code login instead of an API key. Each model call becomes one headless `claude -p` session with no built-in tools; the harness's own tools are offered through structured output, so every pattern runs unchanged ([`claude_code_llm.py`](src/swarmbench/claude_code_llm.py)). The default model is `claude-haiku-4-5`. Hung calls are killed after 15 minutes and retried, as are dropped connections; a usage-limit error stops the run. This backend runs the GPQA comparison ([`benchmarks/gpqa/gpqa_run.py`](benchmarks/gpqa/gpqa_run.py)).

**Other flags:** `--model`, `--effort`, `--seeds 0,1,2`, `--difficulty 1,2,3`, `--repeats`, `--jobs` (concurrent runs, default 4) and `--budget` (token cap per run, default 2,000,000). `--patterns` also accepts the categories `baseline` and `swarm`.

**Results.** Each run writes `runs/<timestamp>/`, which holds `results.jsonl` and `leaderboard.md`. For each run it also keeps the final workspace, `answer.txt` and a `trace.jsonl` of every model and tool call. To print the leaderboard again:

```bash
uv run swarmbench report runs/<timestamp>
```

**Publishing results to the docs.** Copy the run's `results.jsonl` into `docs/results/`, add an entry to [`docs/results/runs.json`](docs/results/runs.json) (id, title, models, files), add the run's markers where its tables should appear (see [`publish.py`](src/swarmbench/publish.py)), then:

```bash
uv run swarmbench publish        # regenerates every results table: README, docs/RESULTS.md, each architecture's README
git add -A && git commit -m "Results: <run>" && git push
```

Tables are rebuilt from the raw data every time, and a test fails if any table is out of date, so the published numbers always match the data. The written analysis around the tables is never touched.

> [!WARNING]
> `run_python` executes model-written code on your machine with your user's permissions, without a sandbox. It is kept inside the run's working directory by convention only. If that matters to you, run the benchmark in a container or VM.

## Repository layout

```text
patterns/
  single_agent/           baseline: pattern.py, README.md
  <architecture>/         one folder per architecture
    pattern.py            implementation
    SOURCE.md             mechanism-to-quote provenance and deviations
    README.md             learning guide
    storyboard.py         frames for the animated walkthrough
    assets/               run-light.gif, run-dark.gif
tasks/<family>/task.py    generators and deterministic graders
src/swarmbench/           harness: core.py, cli.py, runner.py, report.py, viz.py, ...
tests/                    offline tests for patterns, tasks and the OpenAI and Claude Code backends
benchmarks/               published-benchmark runners (tau-bench, BrowseComp, AssistantBench, GPQA, SWE-bench),
                          build_grid.py (recomputes and audits every published score), grid_stats.py
workflows/                Claude Code workflow scripts that drove the tau-bench runs (see workflows/README.md)
docs/RESULTS.md           published-benchmark setup, results, statistics and limitations
docs/results/             raw per-question data behind every published table
docs/PLAN.md              question, fairness rules, metrics, protocol, status
docs/ARCHITECTURES.md     selection rule, sources, cross-cutting limits
docs/DESIGN.md            benchmarking rules: faithfulness, fair comparison, honest reporting
docs/SECURITY.md          threat model: answer keys, contamination, agent shells, secrets
CLAUDE.md, .claude/skills/verify   guidance and the pre-publish check for Claude Code sessions
```

## Adding an architecture or a task

**Architecture.** Create `patterns/<name>/` with the same four files the existing folders have. [claim_board](patterns/claim_board/) and [dual_ledger](patterns/dual_ledger/) are complete examples.

- `pattern.py`: a module docstring (shown by `swarmbench list`), `CATEGORY = "swarm"`, and `run(task, ctx)`, which returns the final answer text. Build agents with `ctx.agent(name, system, tools=None)` and run them concurrently with `ctx.parallel([...])`. `ctx.workspace.fork(label)` gives an isolated copy and `ctx.workspace.adopt(fork)` makes it the graded workspace. The tests pick up new patterns automatically.
- `SOURCE.md`: every mechanism matched to a source quote, every parameter marked as from the source or our choice, every deviation.
- `README.md`: the learning guide, following the structure of the existing ones.
- `storyboard.py`: a `STORYBOARD` dict of frames. Render the GIFs with `uv run python -m swarmbench.viz <name>`.

**Task family.** Create `tasks/<name>/task.py` with `generate(seed, difficulty) -> TaskInstance`: a prompt, initial files, a deterministic `grade` and a `reference` solution that scores 1.0. The tests check the grader against the reference for every seed and difficulty.

## Sources

[`docs/ARCHITECTURES.md`](docs/ARCHITECTURES.md) lists each architecture's primary source and evidence type, the limits that apply to all of them (one model, same tools, scaled down), the designs considered and left out, and what the wider literature says to expect. Per-architecture provenance:

- [orchestrator_workers/SOURCE.md](patterns/orchestrator_workers/SOURCE.md)
- [recursive_planners/SOURCE.md](patterns/recursive_planners/SOURCE.md)
- [claim_board/SOURCE.md](patterns/claim_board/SOURCE.md)
- [dual_ledger/SOURCE.md](patterns/dual_ledger/SOURCE.md)
- [tournament_evolution/SOURCE.md](patterns/tournament_evolution/SOURCE.md)
- [agent_teams/SOURCE.md](patterns/agent_teams/SOURCE.md)
- [planner_generator_evaluator/SOURCE.md](patterns/planner_generator_evaluator/SOURCE.md)
- [single_writer_reviewer/SOURCE.md](patterns/single_writer_reviewer/SOURCE.md)
- [swarm_handoff/SOURCE.md](patterns/swarm_handoff/SOURCE.md)
