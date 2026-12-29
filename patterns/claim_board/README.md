# Claim board

> Equal agents with no leader claim tasks and merge each other's work through git.

| | |
|---|---|
| **Built by** | Nicholas Carlini, Anthropic |
| **Source** | [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler), February 2026 |
| **Published evidence** | A 100,000-line C compiler that builds Linux; no benchmark score |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Claim board, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. There is no orchestrator. Identical agents share one bare git repo, and it is their only way to communicate. Two are shown. *(Carlini ran 16 agents, a few with special roles. Our build runs 4 identical ones.)*
2. Each agent starts in a fresh container with its own clone and no memory. It reads the notes and lock files others left. *(Our build uses a separate folder per session instead of a Docker container.)*
3. Each decides for itself what to do next. Here both pick the same task and write a lock file for it.
4. Agent 1 pushes first, so it holds the lock.
5. Agent 2's push is rejected. Git settles the race, not a coordinator.
6. Agent 2 pulls, sees the task is taken, and picks a different one.
7. Each agent does its task, pulls, merges the others' changes itself, pushes, and removes its lock.
8. When a session ends, the loop starts a new one with a fresh clone and an empty context. The original loop runs forever. *(Our build stops after 3 sessions per agent, or at 70% of the token budget.)*
9. The result is whatever is in the shared repo. *(The original has no reporter. Ours reads the final repo and states the answer in the benchmark's format.)*

</details>

## What makes it different

- Git is the only coordinator. If two agents claim the same task, the second push is rejected.
- Agents restart in a loop with an empty context, so all lasting knowledge lives in the repo.
- Every agent decides for itself what to do next.

## When it should help

- **Good for:** big projects with many separate failures to fix and good tests.
- **Poor fit when:** every agent would hit the same problem. Carlini saw 16 agents stuck on one bug.

## What we changed

- **Scale.** 4 agents with up to 3 sessions each. The original ran 16 in an endless loop.
- **No specialised roles.** Carlini gave some agents jobs such as documentation.
- **No containers.** Each session gets its own folder and clone.
- **Reporter.** We add a read-only agent that states the final answer.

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
uv run swarmbench run --llm fake --patterns claim_board --tasks logic_grid   # free, no model calls
```
