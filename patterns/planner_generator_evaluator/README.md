# Planner, generator, evaluator

> One agent writes the spec, one builds it, and a sceptical one tests it and sends it back.

| | |
|---|---|
| **Built by** | Anthropic (Prithvi Rajasekaran) |
| **Source** | [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps), March 2026 |
| **Published evidence** | Apps judged by the author; no benchmark score |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Planner, generator, evaluator, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The planner expands a short request into an ambitious, high-level spec. It leaves the technical details open.
2. The generator builds the whole spec in one continuous session. *(This is Anthropic's updated harness. Its first version split the build into sprints, each with an agreed contract.)*
3. It hands its work to QA. The agents communicate through files.
4. The evaluator uses the work the way a user would, instead of just reading it. *(Original: clicks through the live app with Playwright. Ours: runs and checks the work with Python.)*
5. It lists the bugs it found and scores each criterion. Every criterion has a hard threshold. *(Original: depth, functionality, visual design, code quality. Ours: the first two, with a pass mark of 7/10 that we chose.)*
6. If any criterion falls below its threshold, the round fails. The generator gets detailed feedback and builds again.
7. Build and QA repeat. The result is the finished work. *(Anthropic's reported run took 3 rounds. Ours stops when every criterion passes or after 3, then asks for the answer.)*

</details>

## What makes it different

- The agent that builds never gets to approve its own work.
- Every criterion has a hard threshold. One failure sends the work back.
- The agents communicate through files.

## When it should help

- **Good for:** tasks just beyond what one agent does reliably.
- **Poor fit when:** one agent already gets it right. Anthropic calls the evaluator "unnecessary overhead" there.

## What we changed

- **Version.** We built Anthropic's updated harness, which drops sprints and sprint contracts.
- **Criteria.** Product depth and functionality only, with a pass mark of 7 out of 10 that we chose.
- **Testing.** The evaluator runs Python. Anthropic's clicked through a live app.
- **Rounds.** At most 3, the number in Anthropic's reported run.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): swebench_verified 0.80.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): not run.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns planner_generator_evaluator --tasks logic_grid   # free, no model calls
```
