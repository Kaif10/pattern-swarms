# Pattern Swarms

A benchmark for multi-agent architectures. Each architecture is a small project under `patterns/`, every one runs on the same harness with the same model, tools and token budget, and all are scored on the same generated tasks by deterministic graders.

- [`docs/PLAN.md`](docs/PLAN.md): the question, fairness rules, task suite, metrics, protocol and status.
- [`docs/ARCHITECTURES.md`](docs/ARCHITECTURES.md): the baseline and the nine architectures under test, who built each, and what they published.
- `patterns/<name>/SOURCE.md`: per architecture, every mechanism traced to its source, and every deviation.

**Status: built and tested offline; not yet run against a real model, so there are no results yet.**

## Setup

```
uv sync                       # needs Python 3.11+ and git (claim_board uses git internally)
uv run pytest                 # offline, no API calls
uv run swarmbench list
```

## Running

```
# plumbing check with a stub model: free, scores are meaningless
uv run swarmbench run --llm fake --patterns all --tasks all

# pilot on the real model (asks for confirmation; spends API credits)
uv run swarmbench run --patterns all --tasks all --seeds 0 --difficulty 1

# main run
uv run swarmbench run --seeds 0,1,2,3,4 --repeats 3 --difficulty 2 --jobs 6

# subsets
uv run swarmbench run --patterns single_agent,claim_board --tasks crafting,multi_doc

uv run swarmbench report runs/<timestamp>
```

Credentials come from `ANTHROPIC_API_KEY` (or an `ant auth login` profile). The default model is `claude-opus-5-5` at `medium` effort for every agent; change both with `--model` and `--effort`. `--budget` caps tokens per run (default 2,000,000).

A swarm run costs several times a single-agent run. Start with the pilot (70 runs).

Each run directory holds `results.jsonl`, `leaderboard.md` and, per run, the final workspace, the answer and a `trace.jsonl` of every model and tool call.

## Safety

`run_python` executes model-written code on this machine with your user's permissions. It is confined to the run's working directory only by convention, not by a sandbox. Run the benchmark in a container or VM if that matters to you.

## Adding a pattern

Create `patterns/<name>/pattern.py` (and a `SOURCE.md` recording where each mechanism comes from):

```python
"""One-line description (shown by `swarmbench list`)."""
CATEGORY = "swarm"            # or "baseline"
from swarmbench.helpers import SOLVER

def run(task, ctx):           # task: the prompt text. Return the final answer text.
    return ctx.agent("solver", SOLVER).run(task)
```

Building blocks on `ctx`: `agent(name, system, tools=None)` (fresh context; `.run()`, `.send()` to continue, `.ask_json(prompt, schema)`), `tools()`, `parallel([...])`, `workspace.fork(label)` / `workspace.adopt(fork)` for isolation, and `helpers.delegate_tool`. The tests pick up new patterns automatically.

## Adding a task family

Create `tasks/<name>/task.py` with `generate(seed, difficulty) -> TaskInstance` (prompt, initial files, a deterministic `grade`, and a `reference` that scores 1.0). The tests check the grader against the reference for every seed and difficulty.
