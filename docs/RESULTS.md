# Results

> [!WARNING]
> **This is a pilot, not a ranking.** Each architecture ran **once** on each of **three** task instances, with a small, cheap model. One run per cell means a single lucky or unlucky run decides each score, and a 95% interval over three instances spans most of the 0-1 range. Read it as "every architecture runs end to end on a real model, and here is roughly what each costs", not as which architecture is best.

## Pilot, 2026-11-29

| | |
|---|---|
| Model | `gpt-5-nano` (OpenAI), reasoning effort `low`, flex tier. The same for every agent in every architecture. |
| Tasks | One instance each of `code_impl`, `crafting` and `multi_doc` at difficulty 3, seed 0. `scheduling` was also attempted; see below. |
| Repeats | 1 |
| Per-run cap | 400,000 tokens |
| Total spend | $0.190: $0.007 to calibrate, $0.183 for the 40-run matrix, under a hard session cap |
| Raw data | [pilot-2026-11-29.jsonl](results/pilot-2026-11-29.jsonl), [calibration-2026-11-29.jsonl](results/calibration-2026-11-29.jsonl) |

**How tasks were chosen.** A calibration sweep ran the single agent on all seven families at difficulty 3. It scored 1.00 on `data_analysis`, `logic_grid` and `bug_hunt`, so those were dropped: a task the baseline already solves cannot show an architecture doing better. It scored below 1 on the four kept.

### Scores on the three tasks every architecture completed

Sorted by mean score. `× base` is tokens used relative to the single agent on the same instances.

| Architecture | Mean | code_impl | crafting | multi_doc | Tokens per run | × base | $ per run | Model calls | Agents |
|---|---|---|---|---|---|---|---|---|---|
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.62 | 0.87 | 0.00 | 1.00 | 25,771 | 1.1 | 0.0011 | 10 | 1 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 0.60 | 0.00 | 1.00 | 0.80 | 139,277 | 5.8 | 0.0063 | 21 | 20 |
| [claim_board](../patterns/claim_board/README.md) | 0.60 | 1.00 | 0.00 | 0.80 | 236,690 | 9.9 | 0.0082 | 73 | 10 |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/README.md) | 0.53 | 1.00 | 0.00 | 0.60 | 148,585 | 6.2 | 0.0035 | 44 | 3 |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.51 | 0.93 | 0.00 | 0.60 | 23,928 | 1.0 | 0.0010 | 11 | 1 |
| [planner_worker_judge](../patterns/planner_worker_judge/README.md) | 0.36 | 0.67 | 0.00 | 0.40 | 171,433 | 7.2 | 0.0086 | 81 | 12 |
| [agent_teams](../patterns/agent_teams/README.md) | 0.33 | 0.20 | 0.00 | 0.80 | 166,148 | 6.9 | 0.0052 | 63 | 4 |
| [tournament_evolution](../patterns/tournament_evolution/README.md) | 0.33 | 0.00 | 0.00 | 1.00 | 145,191 | 6.1 | 0.0066 | 47 | 13 |
| [single_writer_reviewer](../patterns/single_writer_reviewer/README.md) | 0.27 | 0.00 | 0.00 | 0.80 | 90,584 | 3.8 | 0.0025 | 39 | 3 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.00 | 0.00 | 0.00 | 0.00 | 144,218 | 6.0 | 0.0028 | 53 | 4 |

Model calls and agents are means over the three runs.

### What the traces show

- **Most zeros on `code_impl` are agents claiming work they never did.** Four architectures ended with an empty workspace while their final answer said `solution.py` had been written. In `single_writer_reviewer` the writer made no tool calls at all. In `orchestrator_workers` the one subagent made no tool calls. In `dual_ledger` the Coder never produced a code block for the terminal to run. The harness was checked: tools were offered and worked in the same runs for other agents, and the single agent wrote the file with the same tools and the same solver prompt.
- **`tournament_evolution` picked the wrong winner on `code_impl`.** Three of its five candidates wrote a working `solution.py`, but the highest-Elo candidate was one that had written nothing. The ranking agents are shown each candidate's file changes, so this is a judging error by the model, not missing information.
- **`swarm_handoff` mostly behaved like the single agent.** On `code_impl` and `multi_doc` the first agent never handed off. On `crafting` it handed off once, and the receiving agent ended without giving a plan. Its similar score and token use to the baseline follow from that.
- **`orchestrator_workers` hit the 400,000-token per-run cap on `multi_doc`** (7 agents, 148 model calls) and was stopped before answering.
- **`crafting`, the strictly sequential task, was solved only by `dual_ledger`.** It used 195 seconds and the most tokens of any `crafting` run. With one run, this is a single data point.

### `scheduling`: incomplete

The hard spending cap was reached while this task was running. Five architectures had already finished it; the other five were stopped by the cap, so their zeros are not results.

| Architecture | Score | Status |
|---|---|---|
| claim_board | 0.96 | finished |
| orchestrator_workers | 0.93 | finished |
| agent_teams | 0.00 | finished |
| planner_generator_evaluator | 0.00 | finished |
| single_writer_reviewer | 0.00 | finished |
| planner_worker_judge, swarm_handoff, dual_ledger, tournament_evolution, single_agent | not scored | stopped by the session cap |

## What this pilot does and does not show

**Does show:**
- All ten architectures run end to end on a real model through the same harness.
- Typical cost with this model: about $0.001 per run for the single agent, and $0.003 to $0.009 for the multi-agent architectures, which used roughly 4 to 10 times the baseline's tokens.
- A recurring failure with this model at low effort: agents stating they did work that is not in the workspace. Architectures that hand work between agents gave this failure more places to occur, and none of their review steps caught it in these runs.

**Does not show:** which architecture is better. Differences of this size between single runs are within run-to-run noise. The protocol in [PLAN.md](PLAN.md) (5 seeds, 3 repeats, paired comparison against the baseline) is what can answer that, and it needs a larger budget or a cheaper path to many runs.

## Reproduce

```
uv run swarmbench run --llm openai --service-tier flex --effort low --max-cost 0.185 --budget 400000 \
    --patterns all --tasks code_impl,crafting,multi_doc,scheduling --seeds 0 --difficulty 3 --jobs 4
```

Model outputs vary between runs, so scores will differ.
