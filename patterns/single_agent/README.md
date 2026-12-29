# Single agent (baseline)

> One agent with the standard tools works until it gives a final answer. Every design in this repo is measured against it.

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

## Why it's here

A team costs more than one agent, so it has to do better to be worth it. The baseline gets the same model and the same tasks as the teams.

## Limits

40 turns and 2,000,000 tokens per run in the offline harness. It runs once per task, with no retries or voting. Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): swebench_verified 0.70.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): assistantbench 0.28.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): swebench_verified 0.70.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): gpqa_diamond 0.62.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): assistantbench 0.21; browsecomp 0.28; tau_retail 0.90.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns single_agent --tasks logic_grid   # free, no model calls
```
