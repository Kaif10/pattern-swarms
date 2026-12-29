# SWE-bench evidence

The code changes behind the [SWE-bench scores](../../docs/RESULTS.md), so anyone can check them.

- **`<setup>/predictions.jsonl`**: the 20 patches that setup wrote, in SWE-bench's submission format. `single_agent_rerun`, `agent_teams` and `planner_generator_evaluator` are the corrected runs of 29 December 2026.
- **One patch is empty:** `single_agent_rerun` ran out of turns on matplotlib-22865. The official harness doesn't test an empty patch, so it has no report and counts as not fixed.
- **`<setup>/reports/<task>.json`**: the official harness's verdict on each patch, test by test.
- **`gold/reports/`**: the same check on the benchmark's own fixes. All 20 pass, so the test environment was sound.

## Score them yourself

You need Docker and `pip install swebench==5.0.2`. For one setup:

```
python -m swebench.harness.run_evaluation -d princeton-nlp/SWE-bench_Verified \
    -p evidence/swebench/single_agent/predictions.jsonl -id check_single_agent --max_workers 1
```

On Windows, replace `-m swebench.harness.run_evaluation` with `benchmarks/swebench/score_lf.py`, which only fixes line endings.

## What this does and doesn't show

It shows that these patches earn the published scores. How they were made is in `<setup>/logs/<task>.jsonl`: every model reply and tool call of every agent. Some runs were redone after problems in our setup. These are the final patches, and [the results page](../../docs/RESULTS.md) lists every rerun and why.

The patches change open-source projects (such as Django and SymPy) and fall under those projects' licences.
