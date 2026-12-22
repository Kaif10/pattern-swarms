# workflows/

Scripts for Claude Code's **Workflow** runtime, which runs multi-agent orchestration inside a Claude Code session. In a workflow script, `agent(prompt, {model, schema, label, phase})` starts one Claude Code subagent and returns its final text (or JSON when `schema` is given). `parallel([...])` runs several at once, and `args` is the JSON object passed in when the workflow starts. The script itself is plain JavaScript: the control flow is fixed by the code, and only the agents' steps are model calls.

These scripts drove the τ-bench part of the published grid. BrowseComp, AssistantBench and GPQA used the Python runners in [`benchmarks/`](../benchmarks) instead.

| File | What it is |
|---|---|
| `tau_bench_architectures.js` | τ-bench retail dialogs: single agent, `orchestrator_workers`, and the OpenAI customer-service swarm (`swarm_cs`), each talking to τ-bench's simulated customer. |
| `swarm_bench.js` | Earlier runner for web-research and workspace tasks (kept for reference; not used for published numbers). |
| `ports/*.js` (except smoke) | The `orchestrator_workers`, `swarm_handoff` and `tournament_evolution` control flow ported from `patterns/<name>/pattern.py`, with each deviation listed at the top of the file. |
| `ports/smoke*.js` | Offline smoke tests for the ports with stub agents: `node workflows/ports/smoke.js`. |

## Running the τ-bench workflow

1. Set up the τ-bench folder: `tau_session.py`, `tau_user.py`, `tau_role.py` (from [`benchmarks/tau_bench/`](../benchmarks/tau_bench)) and a checkout of `tau-bench-main/`.
2. In Claude Code, ask it to run `workflows/tau_bench_architectures.js` as a workflow with these args:

```json
{"model": "claude-haiku-4-5", "userModel": "claude-sonnet-5-5", "tau_dir": "<tau folder>",
 "base": "<output folder>", "maxTurns": 15, "archs": ["single_agent", "orchestrator_workers", "swarm_cs"],
 "tasks": [0, 1, 2]}
```

3. Each dialog writes a session folder `<base>/<arch>/t<N>`. Score it with `python <tau folder>/tau_session.py reward <session folder>`, or build the audited grid with [`benchmarks/build_grid.py`](../benchmarks/build_grid.py).
