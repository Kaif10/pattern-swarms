# Orchestrator-workers

> A lead agent plans the work, sends out subagents in parallel, and writes the answer from what they report.

| | |
|---|---|
| **Built by** | Anthropic |
| **Source** | [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system), June 2025 |
| **Published evidence** | 90.2% better than a single agent on Anthropic's internal research test |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Orchestrator-workers, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The lead agent receives the task and thinks through its approach.
2. It judges how complex the task is and how many subagents that needs: 1 for a simple fact, more than 10 for complex research.
3. It saves its plan to memory before starting any subagents.
4. It starts several subagents in parallel, each with a brief: objective, output format, tools and sources, boundaries.
5. Each subagent searches on its own, in its own context window, and judges each result before its next step. It can save work to files. *(Original: web search and company tools. Our web benchmarks: web search and fetch. Our offline harness: files and Python.)*
6. Each returns condensed findings, not its whole transcript. The lead waits for the whole set to finish.
7. The lead synthesises the findings and decides whether more research is needed. If so, it starts more subagents.
8. When it has enough, the lead writes the report itself, never through a subagent.
9. A CitationAgent then attaches a source to each claim, and the report is returned. *(Our build skips the CitationAgent, because it adds citations without changing the answer. The lead's report is the answer.)*

</details>

## What makes it different

- The lead decides at run time how many subagents a task needs.
- Each subagent has its own context window and sends back condensed findings, not its transcript.
- The lead writes the final answer itself.

## When it should help

- **Good for:** research that splits into separate threads.
- **Poor fit when:** steps depend on each other, or every agent needs the same context. Anthropic says most coding falls here.

## What we changed

- **No CitationAgent.** It adds sources without changing the answer.
- **One model for every agent.** Anthropic used Opus 4 to lead and Sonnet 4 for subagents. We tested a similar mix separately; see the [results](../../docs/RESULTS.md).
- **Tools.** The web benchmarks use web search and fetch. The offline harness has only files and Python.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): assistantbench 0.39. With answer formats equalised: 0.40 against the single agent's 0.38. Its BrowseComp rerun is inconclusive (see RESULTS).
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): tau_retail 0.90.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns orchestrator_workers --tasks logic_grid   # free, no model calls
```
