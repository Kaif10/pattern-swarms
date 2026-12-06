# Pattern Swarms

A learning guide to nine multi-agent architectures that labs and companies have built and published, each reimplemented from its primary source and run on one shared harness. Every agent in every architecture gets the same model, the same tools and the same token budget, and a single-agent baseline runs on the same footing. All of them are scored on seven generated task families by deterministic graders.

> [!NOTE]
> **Status:** built, tested offline, and run once on a real model. A 22-cent pilot with `gpt-5-nano` ran every architecture once on four tasks; it shows they all work end to end and what each costs, but it is far too small to rank them. See [docs/RESULTS.md](docs/RESULTS.md).

Each architecture has its own folder, `patterns/<name>/`. Inside you'll find `pattern.py` (the implementation) and `SOURCE.md`, which traces every mechanism to a quote from the source and records every deviation. There is also a `README.md` (a learning guide with diagrams and an animated walkthrough) and `storyboard.py`, which produces the animation.

<table>
<tr>
<td align="center"><a href="patterns/orchestrator_workers/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/orchestrator_workers/assets/run-dark.gif"><img alt="Animated walkthrough of orchestrator_workers" src="patterns/orchestrator_workers/assets/run-light.gif" width="280"></picture></a><br/><b>orchestrator_workers</b><br/>Anthropic</td>
<td align="center"><a href="patterns/planner_worker_judge/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/planner_worker_judge/assets/run-dark.gif"><img alt="Animated walkthrough of planner_worker_judge" src="patterns/planner_worker_judge/assets/run-light.gif" width="280"></picture></a><br/><b>planner_worker_judge</b><br/>Cursor</td>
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

## Results on published benchmarks (2026-12-06)

Each benchmark's official data, prompt format and scoring, with a single-agent calibration first so that only benchmarks with headroom are used.

**τ-bench retail** (LangChain's single agent vs supervisor vs swarm comparison), test tasks 0-19, scored by τ-bench's own reward. Run twice: with Claude Haiku 4.5, the oldest and weakest Claude model available, and with Haiku 5.5.

All agents on Haiku 4.5:

<!-- publish:table tau-bench-haiku45-2026-12-06 compact -->
| Architecture | Mean | tau_retail | Tokens vs single agent |
|---|---|---|---|
| [swarm_handoff](patterns/swarm_handoff/README.md) | 0.90 | 0.90 | - |
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | 0.85 | 0.85 | - |
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.85 | 0.85 | - |
<!-- /publish -->

All agents on Haiku 5.5:

<!-- publish:table tau-bench-2026-12-06 compact -->
| Architecture | Mean | tau_retail | Tokens vs single agent |
|---|---|---|---|
| [swarm_handoff](patterns/swarm_handoff/README.md) | 0.95 | 0.95 | - |
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.90 | 0.90 | - |
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | 0.85 | 0.85 | - |
<!-- /publish -->

**What it shows:** on both models, no architecture beat the single agent by more than one task out of 20, which is within noise. The weaker model didn't open a gap: Haiku 4.5 alone scored 17/20. In both runs the architectures collapsed into a single agent. The swarm's first agent answered every turn and never handed off. The supervisor rarely delegated: 2 subagents in 20 conversations on Haiku 4.5. With every agent given the same tools, neither model saw a reason to split the work.

**Other benchmarks:**
- **GPQA Diamond:** every model scored 88-95% alone, so there was no room for an architecture to help.
- **BrowseComp:** Opus scored 16/18 alone; a full run was blocked by Claude Code's limit of 200 web searches per session.
- **GAIA:** not run, because it is gated behind a Hugging Face login.

Details, audits and problems found: [docs/RESULTS.md](docs/RESULTS.md#published-benchmarks-2026-12-06).

## Results with Claude models

### On tasks built to test each architecture's claim (2026-12-03)

Three new tasks, each aimed at one architecture's published advantage: 20 independent bugs for Carlini's leaderless agents, a 9-module build for Cursor's planners, and a data task with three planted dead ends for Magentic-One's re-planning.

<!-- publish:table claude-2026-12-03 compact -->
| Architecture | Mean | dead_end | many_bugs | module_build | Tokens vs single agent |
|---|---|---|---|---|---|
| [claim_board](patterns/claim_board/README.md) | 1.00 | 1.00 | 1.00 | 1.00 | 13.0× |
| [dual_ledger](patterns/dual_ledger/README.md) | 1.00 | 1.00 | 1.00 | - | 25.1× |
| [planner_worker_judge](patterns/planner_worker_judge/README.md) | 1.00 | 1.00 | 1.00 | 1.00 | 7.0× |
| [single_agent](patterns/single_agent/README.md) (baseline) | 1.00 | 1.00 | 1.00 | 1.00 | 1.0× |
<!-- /publish -->

**What it shows:** Opus solved every claim test alone, so no architecture could beat the single agent, and the multi-agent ones used about 7 to 25 times the tokens. The architectures did use their mechanisms: Cursor's planner split the build into 7 worker tasks, Carlini's agents divided the bugs through lock files, and Magentic-One re-planned. But at this size their claimed advantages did not turn into better scores. One result (`dual_ledger` on `module_build`) is excluded as invalid: the session's chat messages leaked into its Coder, which answered them instead of coding. Details in [docs/RESULTS.md](docs/RESULTS.md#claude-run-on-claim-tests-2026-12-03).

### On two earlier tasks (2026-12-01)

The baseline and the three highest scorers from the pilot below, run as Claude Code subagents: Opus 5.5, plus Sonnet 5.5 in the roles where each source used a weaker model. One run each, on the same two tasks the pilot's small model found hardest.

<!-- publish:table claude-2026-12-01 compact -->
| Architecture | Mean | code_impl | crafting | Tokens vs single agent |
|---|---|---|---|---|
| [claim_board](patterns/claim_board/README.md) | 1.00 | 1.00 | 1.00 | 15.7× |
| [dual_ledger](patterns/dual_ledger/README.md) | 1.00 | 1.00 | 1.00 | 8.3× |
| [planner_worker_judge](patterns/planner_worker_judge/README.md) | 1.00 | 1.00 | 1.00 | 4.1× |
| [single_agent](patterns/single_agent/README.md) (baseline) | 1.00 | 1.00 | 1.00 | 1.0× |
<!-- /publish -->

**What it shows:** with a frontier model, the single agent solves both tasks alone, so no architecture can beat it here. The multi-agent ones match it at 4 to 16 times the tokens. That's an honest result for small tasks, and it agrees with the sources: they say multi-agent systems pay off on work too large or too parallel for one agent, which these tasks are not. The small model's main failure, agents claiming work they had not done, did not occur.

**Checks:** all 200 agent tool calls were audited, and none read the repo, graders or hidden tests. Every read-only or no-tools role kept to its rules. One harness bug (a file written to the wrong folder) was found, fixed and re-run; details in [docs/RESULTS.md](docs/RESULTS.md#claude-run-2026-12-01).

## Pilot results

> [!WARNING]
> **Not a ranking, and not each architecture's real capability.** One run per architecture per task, with OpenAI's smallest model (`gpt-5-nano`) at low reasoning effort, on four small tasks, for $0.224 in total. The architectures were built and reported on with frontier models, often on tasks lasting hours or days, so a cheap model on minute-long tasks understates what they can do. It particularly hurts designs that pass work between many agents, because every hand-off is another chance for a weak model to fail. Read these numbers as "everything runs end to end, and here is what each costs", not as which architecture is best.

<!-- publish:table pilot-2026-11-29 compact -->
| Architecture | Mean | code_impl | crafting | multi_doc | scheduling | Tokens vs single agent |
|---|---|---|---|---|---|---|
| [claim_board](patterns/claim_board/README.md) | 0.69 | 1.00 | 0.00 | 0.80 | 0.96 | 10.8× |
| [dual_ledger](patterns/dual_ledger/README.md) | 0.67 | 0.00 | 1.00 | 0.80 | 0.86 | 10.0× |
| [planner_worker_judge](patterns/planner_worker_judge/README.md) | 0.52 | 0.67 | 0.00 | 0.40 | 1.00 | 6.9× |
| [swarm_handoff](patterns/swarm_handoff/README.md) | 0.47 | 0.87 | 0.00 | 1.00 | 0.00 | 1.1× |
| [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md) | 0.40 | 1.00 | 0.00 | 0.60 | 0.00 | 6.9× |
| [single_agent](patterns/single_agent/README.md) (baseline) | 0.38 | 0.93 | 0.00 | 0.60 | 0.00 | 1.0× |
| [agent_teams](patterns/agent_teams/README.md) | 0.25 | 0.20 | 0.00 | 0.80 | 0.00 | 6.8× |
| [tournament_evolution](patterns/tournament_evolution/README.md) | 0.25 | 0.00 | 0.00 | 1.00 | 0.00 | 8.9× |
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | 0.23 | 0.00 | 0.00 | 0.00 | 0.93 | 5.9× |
| [single_writer_reviewer](patterns/single_writer_reviewer/README.md) | 0.20 | 0.00 | 0.00 | 0.80 | 0.00 | 3.6× |
<!-- /publish -->

Scores run from 0 to 1. The tasks are the four of seven where the single agent did not already score 1.00 in a calibration sweep.

**How noisy one run is.** The single agent scored 0.93 and then 0.00 on the identical scheduling task, an hour apart. Gaps of this size between single runs are within the noise.

**What the traces show:**
- **Agents claiming work they didn't do.** Most zeros on `code_impl` are agents stating they wrote `solution.py` when nothing was written. No architecture's review step caught it.
- **A wrong tournament winner.** `tournament_evolution` had three candidates with working code but crowned one that had written nothing.
- **Handoffs that rarely happened.** In `swarm_handoff`, the first agent usually answered on its own, so it behaved almost exactly like the single agent.
- **Crafting.** Only `dual_ledger` solved the strictly sequential crafting task.

Full write-up, costs, raw data and how to reproduce: [docs/RESULTS.md](docs/RESULTS.md). Getting representative results needs a strong model and the full protocol in [docs/PLAN.md](docs/PLAN.md) (5 instances per task, 3 repeats each).

## The architectures

How architectures were chosen: a lab, company or engineer built it, used it on real work, and published how it works. The baseline is [`single_agent`](patterns/single_agent/README.md), one agent in a tool loop with the four workspace tools. Every architecture is measured against it on the same task instances.

| Architecture | Built by | Core idea | Who decides the split of work | How agents communicate | Parallel? | Published evidence |
|---|---|---|---|---|---|---|
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | Anthropic | A lead plans, saves the plan to memory, runs subagents with structured briefs, synthesises their condensed reports and writes the answer itself | The lead | Briefs and reports through the lead; a shared directory | Yes | Internal research eval results |
| [planner_worker_judge](patterns/planner_worker_judge/README.md) | Cursor | Planners create tasks but never implement; isolated workers do one task each; a judge decides whether a fresh cycle starts | Planners and recursive sub-planners | Task list, one task text per worker; a shared directory, the only thing kept between cycles | Yes, workers | Case study: the FastRender browser |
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
        PWJ["planner_worker_judge<br/>planners, isolated workers, judge"]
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
    CB -.-|"Cursor tried a flat, lock-based shape first and moved away from it"| PWJ
    OW -.-|"LangChain compared supervisor and swarm"| SH
    SWR -.-|"argues against parallel writers"| OW
    PGE -.-|"absolute threshold versus pairwise ranking"| TE
```

Main contrasts the READMEs draw:

- **Leaderless success versus leaderless failure.** Carlini reports a leaderless swarm of 16 agents building a C compiler. Cursor reports that its own first attempt, equal-status agents claiming tasks through a shared file with locks, did not scale: "Twenty agents would slow down to the effective throughput of two or three". Cursor replaced it with planners, workers and a judge. `claim_board` and `planner_worker_judge` implement both shapes.
- **Parallel writers or one writer.** `orchestrator_workers`, `agent_teams`, `planner_worker_judge` and `claim_board` let several agents change files at once. Cognition argues "Actions carry implicit decisions, and conflicting decisions carry bad results" and keeps writes single-threaded. Anthropic's research-system post also says "most coding tasks involve fewer truly parallelizable tasks than research".
- **What crosses between agents.** In `swarm_handoff` the entire conversation crosses each handoff unchanged. In `orchestrator_workers` only a brief goes out and a condensed report comes back. In `single_writer_reviewer` the reviewer is deliberately given none of the writer's context, only the diff.
- **How work is judged.** `planner_generator_evaluator` scores each criterion against a fixed threshold. `tournament_evolution` ranks candidates against each other in head-to-head matches. In `dual_ledger` the Orchestrator judges its own team's progress through the ledger questions, with no separate verifier.
- **Fresh starts.** `planner_worker_judge` discards every agent each cycle and keeps only the directory. `dual_ledger` clears every agent's context after a re-plan but keeps an updated fact sheet. `claim_board` sessions start from a fresh clone, so the repo is the only memory.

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
9. [planner_worker_judge](patterns/planner_worker_judge/README.md): read right after claim_board. It is Cursor's account of why the flat shape failed for them and the hierarchy they adopted.
10. [tournament_evolution](patterns/tournament_evolution/README.md): a different idea altogether. The agents produce competing whole solutions, and one is selected rather than merged.

## How the benchmark works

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

**Fairness rules** (from [`docs/PLAN.md`](docs/PLAN.md), enforced in code):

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
tests/                    offline tests for patterns, tasks and the OpenAI backend
docs/PLAN.md              question, fairness rules, metrics, protocol, status
docs/ARCHITECTURES.md     selection rule, sources, cross-cutting limits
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
- [planner_worker_judge/SOURCE.md](patterns/planner_worker_judge/SOURCE.md)
- [claim_board/SOURCE.md](patterns/claim_board/SOURCE.md)
- [dual_ledger/SOURCE.md](patterns/dual_ledger/SOURCE.md)
- [tournament_evolution/SOURCE.md](patterns/tournament_evolution/SOURCE.md)
- [agent_teams/SOURCE.md](patterns/agent_teams/SOURCE.md)
- [planner_generator_evaluator/SOURCE.md](patterns/planner_generator_evaluator/SOURCE.md)
- [single_writer_reviewer/SOURCE.md](patterns/single_writer_reviewer/SOURCE.md)
- [swarm_handoff/SOURCE.md](patterns/swarm_handoff/SOURCE.md)
