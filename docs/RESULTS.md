# Results

> [!WARNING]
> **This is a pilot, not a ranking.** Each architecture ran **once** on each of **four** task instances, with a small, cheap model. One run per cell means a single lucky or unlucky run decides each score, and a 95% interval over four instances spans most of the 0-1 range. The single agent scored 0.93 and then 0.00 on the identical scheduling task an hour apart (see below). Read it as "every architecture runs end to end on a real model, and here is roughly what each costs", not as which architecture is best.

## Pilot, 2026-11-29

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

| Architecture | Mean | code_impl | crafting | multi_doc | scheduling | Tokens per run | × base | $ per run | Model calls | Agents |
|---|---|---|---|---|---|---|---|---|---|---|
| [claim_board](../patterns/claim_board/README.md) | 0.69 | 1.00 | 0.00 | 0.80 | 0.96 | 213,355 | 10.8 | 0.0105 | 66 | 10 |
| [dual_ledger](../patterns/dual_ledger/README.md) | 0.67 | 0.00 | 1.00 | 0.80 | 0.86 | 196,534 | 10.0 | 0.0072 | 26 | 25 |
| [planner_worker_judge](../patterns/planner_worker_judge/README.md) | 0.52 | 0.67 | 0.00 | 0.40 | 1.00 | 136,108 | 6.9 | 0.0074 | 66 | 11 |
| [swarm_handoff](../patterns/swarm_handoff/README.md) | 0.47 | 0.87 | 0.00 | 1.00 | 0.00 | 21,288 | 1.1 | 0.0011 | 8 | 1 |
| [planner_generator_evaluator](../patterns/planner_generator_evaluator/README.md) | 0.40 | 1.00 | 0.00 | 0.60 | 0.00 | 136,322 | 6.9 | 0.0041 | 38 | 3 |
| [single_agent](../patterns/single_agent/README.md) (baseline) | 0.38 | 0.93 | 0.00 | 0.60 | 0.00 | 19,682 | 1.0 | 0.0008 | 9 | 1 |
| [agent_teams](../patterns/agent_teams/README.md) | 0.25 | 0.20 | 0.00 | 0.80 | 0.00 | 133,008 | 6.8 | 0.0046 | 50 | 4 |
| [tournament_evolution](../patterns/tournament_evolution/README.md) | 0.25 | 0.00 | 0.00 | 1.00 | 0.00 | 174,893 | 8.9 | 0.0096 | 49 | 19 |
| [orchestrator_workers](../patterns/orchestrator_workers/README.md) | 0.23 | 0.00 | 0.00 | 0.00 | 0.93 | 116,199 | 5.9 | 0.0028 | 42 | 4 |
| [single_writer_reviewer](../patterns/single_writer_reviewer/README.md) | 0.20 | 0.00 | 0.00 | 0.80 | 0.00 | 70,721 | 3.6 | 0.0022 | 30 | 2 |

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
