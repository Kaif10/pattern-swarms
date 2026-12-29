# Single writer, clean reviewer

> One agent makes every change. A second, with no knowledge of the task, reviews the diff.

| | |
|---|---|
| **Built by** | Cognition (makers of Devin) |
| **Source** | [Multi-Agents: What's Actually Working](https://cognition.com/blog/multi-agents-working), April 2026, and [Don't Build Multi-Agents](https://cognition.com/blog/dont-build-multi-agents), June 2025 |
| **Published evidence** | Cognition reports its reviewer finds 2 bugs per pull request on average |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Single writer, clean reviewer, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. One agent does all the writing, in one continuous context. Other agents add intelligence, not changes.
2. It can ask a read-only helper a well-defined question. It waits for the answer: nothing runs in parallel. *(Helpers come from Cognition's first post, which describes Claude Code's subagents this way.)*
3. When the work is ready, a reviewer with a completely clean context gets the diff. It never sees the task or the writer's reasoning. *(Our build also shows it the writer's final answer, because some benchmark tasks change no files.)*
4. It rediscovers what it needs by reading the code from scratch, so it can question choices the writer took for granted.
5. It reports what it found, such as logic errors and missing edge cases.
6. The writer filters the findings using its wider context, such as what the user asked for, and fixes the ones it keeps.
7. The two go around again until most bugs are resolved. *(Cognition gives no limit. Our build stops when nothing is found or kept, or after 3 rounds, with a fresh reviewer each time.)*

</details>

## What makes it different

- Only one agent writes, so changes can't conflict.
- The reviewer starts with a clean context, so it can question what the writer took for granted.
- The writer decides which findings to act on.

## When it should help

- **Good for:** code where a second look is worth paying for.
- **Poor fit when:** the work needs many hands at once.

## What we changed

- **Rounds.** At most 3, with a fresh reviewer each time. Cognition gives no number, and its current product remembers earlier findings.
- **Final answer.** The reviewer also sees the writer's answer, because some tasks change no files.
- **No "Smart Friend".** That idea needs a second, stronger model.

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
uv run swarmbench run --llm fake --patterns single_writer_reviewer --tasks logic_grid   # free, no model calls
```
