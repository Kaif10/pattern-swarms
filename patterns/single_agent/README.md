# Baseline: one agent in a tool loop

> One agent with the standard tools works on the task until it gives a final answer. Every multi-agent architecture in this repo is measured against it.

| | |
|---|---|
| Role | Baseline, not a published architecture |
| Implementation | [`pattern.py`](pattern.py) (one line of logic) |
| Agents in a run | 1 |
| Runs agents in parallel? | No. Tool calls from one model turn do run in parallel (harness behaviour). |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of the single-agent baseline, step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. One agent receives the task. It has the same four tools and the same model as every agent in every architecture.
2. Each turn, the whole conversation so far goes to the model, which replies with text and tool calls.
3. The harness runs the tool calls in the working directory and adds the results to the conversation.
4. This repeats until the model replies without a tool call, or after 40 turns or the run's token budget.
5. Its last message is the answer. Every architecture is compared against this, on the same instances.

</details>

## Why a baseline

A multi-agent system spends more tokens than one agent: more agents, more prompts, more hand-offs. It earns that cost only if it does better than a single agent given the same model, tools and budget. Several published studies report that, under equal conditions, multi-agent systems often do not (see [docs/ARCHITECTURES.md](../../docs/ARCHITECTURES.md#what-the-literature-says-to-expect)). So every result in this benchmark is reported as a paired difference against this baseline on the same task instances.

## How it works

The whole pattern is:

```python
def run(task, ctx):
    return ctx.agent("solver", SOLVER).run(task)
```

`ctx.agent` creates an agent with the harness's four tools, and `run` drives the shared tool loop in [`core.py`](../../src/swarmbench/core.py) (`Agent.send`):

```mermaid
flowchart LR
    T["Task"] --> A["Solver agent"]
    A -->|"conversation so far"| M["Model"]
    M -->|"text and tool calls"| A
    A -->|"tool calls"| X["Tools<br/>list, read, write, run Python"]
    X -->|"results"| A
    X --> W["Working directory"]
    A -->|"reply without tool calls"| F["Final answer"]
```

1. The task is the first user message.
2. Each turn the model sees the whole conversation and replies.
3. If the reply contains tool calls, the harness runs them (in parallel when there are several), appends the results, and asks again.
4. The loop ends when the model replies without a tool call. Its text is the answer.
5. Limits: 40 turns per agent (on the last turn the model is told to answer), a token budget per run (2,000,000 by default, `--budget`), and tool output cut at 20,000 characters.

## The prompt

The baseline uses the shared `SOLVER` prompt from [`helpers.py`](../../src/swarmbench/helpers.py), which several architectures also use for their solving agents:

> You are solving a task autonomously. Use the tools to inspect files, write files and run Python in the working directory when that helps. Check your work before finishing. Your final message must give the final answer in exactly the format the task asks for.

## What it is not

- **Not a "weak" baseline.** It has every tool the architectures' agents have, can check its own work by running code, and has the same model and effort.
- **Not equal-cost.** It usually uses far fewer tokens than the architectures. The leaderboard reports tokens relative to it, so a gain can be weighed against its cost.
- **No sampling or retries.** It runs once per repeat. A comparison against "same tokens, no teamwork" (for example sampling the single agent several times) is not included; see the known gap in [docs/PLAN.md](../../docs/PLAN.md).

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.85.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.90.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): dead_end 1.00; many_bugs 1.00; module_build 1.00.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): code_impl 1.00; crafting 1.00.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.93; crafting 0.00; multi_doc 0.60; scheduling 0.00.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

```
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns single_agent --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns single_agent --tasks logic_grid --max-cost 0.01
```
