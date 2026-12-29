# Magentic-One

> An Orchestrator keeps a written plan, checks progress before every step, and picks one specialist at a time.

| | |
|---|---|
| **Built by** | Microsoft Research |
| **Source** | [Magentic-One](https://arxiv.org/abs/2411.04468), November 2024, and its [code](https://aka.ms/magentic-one) |
| **Published evidence** | 38% on GAIA, 32.8% on WebArena, 27.7% on AssistantBench |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Magentic-One, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. Outer loop: the Orchestrator lists the facts (given, to look up, to derive, educated guesses), then writes a plan.
2. It broadcasts the task ledger to the conversation that every agent sees.
3. Inner loop: before every step it answers five questions. Done? Looping? Progressing? Who speaks next? With what instruction?
4. It picks one agent per step. Here the WebSurfer looks something up and reports back. *(Original: a real Chromium browser. Our web benchmarks: web search and page fetch. Our offline harness has no WebSurfer.)*
5. Next, the FileSurfer opens a file. It can only read, not edit.
6. The Coder writes a program but can't run it. ComputerTerminal, which has no model, runs it and posts the output.
7. If the team is looping or not making progress, a stall counter goes up.
8. When it passes 2, the Orchestrator works out what went wrong, rewrites the facts and plan, and clears every agent's context.
9. When the request is satisfied, or a limit is reached, it reviews the conversation and gives a final answer or its best guess.

</details>

## What makes it different

- Two ledgers: one for facts and the plan, one for progress.
- It notices when the team is stuck, works out why, and starts again with a new plan.
- Only one agent acts at a time, and all of them share one conversation.

## When it should help

- **Good for:** long tasks with many steps and different tools.
- **Poor fit when:** the task is short. The authors suspect the overhead then costs more than it gains.

## What we changed

- **WebSurfer.** Microsoft's drives a real browser. In our web benchmarks it uses web search and page fetch, and the offline harness leaves it out.
- **Code.** ComputerTerminal runs Python only, not shell scripts.
- **Prompts** are Microsoft's own, apart from lines about tools we don't have.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): assistantbench 0.34; browsecomp 0.50. BrowseComp covers the first 20 of the 50 questions; on those 20 the single agent scored 0.30. Not run on τ-bench (see RESULTS).

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns dual_ledger --tasks logic_grid   # free, no model calls
```
