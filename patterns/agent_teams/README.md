# Agent teams

> A lead and its teammates share a task list and message each other directly.

| | |
|---|---|
| **Built by** | Anthropic (Claude Code, experimental) |
| **Source** | [Orchestrate teams of Claude Code sessions](https://code.claude.com/docs/en/agent-teams) |
| **Published evidence** | None |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Agent teams, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The lead creates tasks in a shared list. Task 3 depends on task 1, so it shows as blocked.
2. The lead spawns teammates. Each gets its own context window and the lead's spawn prompt, not the lead's conversation.
3. Teammates pick up unassigned, unblocked tasks themselves: A takes task 1 and B takes task 2. The lead can also assign tasks.
4. They work at the same time, each in its own session, in the same project.
5. B finishes and goes idle. The lead is notified automatically, with B's final answer.
6. A completes task 1, which unblocks task 3 automatically.
7. A messages B directly, without going through the lead. The message wakes B in the same conversation.
8. B claims task 3, now unblocked, and finishes it.
9. The lead synthesises the team's findings. *(Our build ends the run once everyone is idle, with one last lead turn for the answer. In Claude Code, the user ends the session.)*

</details>

## What makes it different

- Teammates talk to each other, not only to the lead.
- They pick up unblocked tasks themselves, and finishing a task unblocks the ones that depend on it.
- A message wakes an idle teammate in the same conversation.

## When it should help

- **Good for:** work that teammates can do independently.
- **Poor fit when:** tasks are sequential, or several agents would edit the same file.

## What we changed

- **Ending.** Our run stops when everyone is idle, then asks the lead for the answer. In Claude Code, the user ends the session.
- **Limits.** At most 20 lead wake-ups and 12 turns per teammate. The original has none.
- **Claims.** We refuse a claim on a blocked task. The docs don't say what Claude Code does.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): swebench_verified 0.75.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): not run.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns agent_teams --tasks logic_grid   # free, no model calls
```
