# Recursive planners

> Planners split the work and never write code. Each worker does one task in its own copy of the repo.

| | |
|---|---|
| **Built by** | Cursor |
| **Source** | [Towards self-driving codebases](https://cursor.com/blog/self-driving-codebases), February 2026 |
| **Published evidence** | A web browser built in a week-long run; no benchmark score |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Recursive planners, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The root planner owns the whole goal. It studies the current state of the repo but never writes code.
2. It hands out a specific, targeted task. It isn't told who picks the task up, or when.
3. When its scope can be split, it spawns a subplanner that fully owns a narrower slice. Subplanners can do the same. *(Cursor's runs peaked at several hundred agents. Our build caps a run at 16 tasks and 4 subplanners.)*
4. The subplanner hands out tasks for its own slice.
5. Each worker knows only its own task and works in its own copy. Workers push their own changes: there is no integrator.
6. A finished worker writes one handoff: what it did, plus concerns, deviations and findings. It goes only to the planner that asked.
7. The handoff arrives as a follow-up message. The planner pulls in the latest repo and can keep planning.
8. The subplanner gets its own workers' handoffs, then passes what matters up to the planner above it.
9. There is no judge. The result is the codebase itself. *(Cursor gives no stopping rule. Ours: stop when the root planner has nothing outstanding, then ask it for the answer.)*

</details>

## What makes it different

- Planners can hand part of their scope to subplanners, which can do the same.
- Workers know only their own task and report only to the planner that asked.
- There is no judge and no integrator. Workers push their own changes.

## When it should help

- **Good for:** large projects with many separable parts.
- **Poor fit when:** the job is one small, tightly connected fix.

## What we changed

- **Scale.** At most 16 tasks and 4 subplanners. Cursor's runs peaked at several hundred agents.
- **Ending.** Cursor gives no stopping rule. Ours stops when the root planner has nothing outstanding, then asks it for the answer.
- **Prompts are ours.** Cursor published its rules, not its prompts.
- **Version.** This is the February 2026 design. The July one can't be rebuilt from what is public.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): swebench_verified 0.80.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): not run.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns recursive_planners --tasks logic_grid   # free, no model calls
```
