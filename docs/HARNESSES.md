# How our setup differs from the labs'

This repo rebuilds nine published designs and tests them on short public benchmark tasks. It doesn't recreate the labs' own experiments. This page shows the gap for each design, so you can judge how far a result carries.

## In short

- **Same in both:** the roles, who talks to whom, who decides, and the stopping rules, wherever the source describes them. Prompts are copied where the lab published them and written by us where it didn't.
- **Different:** the model (Claude Haiku 4.5 for every agent), the size (far fewer agents, minutes instead of hours or days), the tools, and the tasks.
- **What that means:** our results say what each design adds on short tasks with a small model. They can't confirm or refute what a lab reported on its own project.

## Design by design

| Design | What the lab ran | What we ran |
|---|---|---|
| [orchestrator_workers](../patterns/orchestrator_workers/SOURCE.md) (Anthropic) | Opus 4 lead and Sonnet 4 subagents, 3-5 at a time, on a private research test | Haiku 4.5 for all, Anthropic's published prompts, on AssistantBench, BrowseComp and τ-bench. No citation step. Usually one subagent at a time |
| [agent_teams](../patterns/agent_teams/SOURCE.md) (Anthropic) | A feature of Claude Code, directed by a person. No benchmark published | The documented task list, messages and wake-ups in our own harness, unattended, on SWE-bench |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/SOURCE.md) (Anthropic) | Whole apps: about 4 hours and $124, or 6 hours and $200 for an earlier version. The evaluator clicked through the live app | Single bug fixes, about $5 each. The evaluator reads files and runs Python |
| [claim_board](../patterns/claim_board/SOURCE.md) (Carlini, Anthropic) | 16 agents in Docker containers building a C compiler in an endless loop | 4 agents, 3 sessions each, on single bug fixes, in separate folders without containers |
| [recursive_planners](../patterns/recursive_planners/SOURCE.md) (Cursor, February 2026) | Hundreds of agents working for days on a web browser | At most 16 workers and 4 subplanners per bug. No subplanner was ever started. Cursor has since published a newer version |
| [single_writer_reviewer](../patterns/single_writer_reviewer/SOURCE.md) (Cognition) | Devin and Devin Review on real pull requests | One writer and a fresh reviewer on SWE-bench bugs |
| [dual_ledger](../patterns/dual_ledger/SOURCE.md) (Microsoft, Magentic-One) | GPT-4o, one variant with o1-preview, with a real Chromium browser, on GAIA, AssistantBench and WebArena | Haiku 4.5 with web search and page fetch instead of a browser, on AssistantBench and BrowseComp. Microsoft's published prompts |
| [swarm_handoff](../patterns/swarm_handoff/SOURCE.md) (OpenAI) | Example code for an airline help desk and a research agent. No benchmark published | Both examples adapted: the help desk to τ-bench's store, the research agent to web questions |
| [tournament_evolution](../patterns/tournament_evolution/SOURCE.md) (Google) | Gemini 2.0 running for hours on open research goals, plus a check on GPQA | Haiku 4.5, at most 3 rounds, on 20 GPQA questions |

Every mechanism and every deviation, with quotes, is in each design's `SOURCE.md`.

## The harness itself

- **One session per step.** On SWE-bench and GPQA, every model step is a new headless Claude Code session that gets a written record of the earlier steps. Private reasoning isn't carried over, so agents reread files more than they would in a normal session, and costs are higher.
- **Two at a time.** On SWE-bench, at most two agents of a team ran at the same moment, to fit one laptop.
- **No project dependencies.** On SWE-bench, agents could run Python but often couldn't import the project they were fixing. The official tests ran afterwards, in Docker.
- **The web, τ-bench and SWE-bench scores aren't comparable to leaderboards,** which use other models, tools and budgets.

## Run it yourself

These commands need no API key and make no model calls:

```bash
git clone https://github.com/Kaif10/pattern-swarms && cd pattern-swarms
uv sync
uv run swarmbench run --llm fake --patterns all --tasks logic_grid   # every design, with a stub model
python evidence/check_claims.py                                      # recount our claims from the logs
uv run swarmbench publish --check                                    # tables match the data
```

One real run of a design, on your Claude Code login (uses your plan's limits):

```bash
uv run swarmbench run --llm claude-code --model claude-haiku-4-5 --patterns agent_teams --tasks logic_grid
```

To repeat a benchmark, download its data as described in [benchmarks/README.md](../benchmarks/README.md), then for example:

```bash
# SWE-bench: <design> <dataset .jsonl> <folder of project sources> <output folder> <model> <tasks> <agents at once>
uv run python benchmarks/swebench/swe_run.py agent_teams verified.jsonl src out_agent_teams claude-haiku-4-5 20 2
# BrowseComp: <design> <questions .json> <output folder> <model> <questions at once>
uv run python benchmarks/browsecomp/bc_run.py orchestrator_workers bc_questions.json out_ow claude-haiku-4-5 1
```

Agents don't behave the same way twice. In our own two runs, the same single agent got 14 and then 21 of the same 50 BrowseComp questions, so expect similar behaviour, not identical scores.
