# Swarm handoffs

> Specialists pass one conversation between them. There is no supervisor.

| | |
|---|---|
| **Built by** | OpenAI |
| **Source** | [Swarm](https://github.com/openai/swarm) and the [Agents SDK](https://openai.github.io/openai-agents-python/handoffs/) |
| **Published evidence** | LangChain tested this shape on τ-bench retail and published charts only |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of Swarm handoffs, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. There is no supervisor. The task starts one conversation that every agent will share. *(These roles come from OpenAI's Agents SDK docs. Our τ-bench runs use Swarm's better-known shape: triage, then specialists.)*
2. One agent is active at a time. It has its own instructions and tools, and adds its turns to the conversation.
3. To hand off, it calls a function named after the next agent. Control moves as soon as that call returns.
4. The new agent sees the entire conversation so far. Only the instructions and tools change.
5. Any agent can hand off to another, as often as needed, including back again. *(Swarm sets no limit by default. Our build stops allowing handoffs after 8.)*
6. When the active agent replies without handing off, the run ends and that reply is the answer.

</details>

## What makes it different

- A handoff is a function call that changes which agent is in charge.
- The next agent sees the full conversation. Only the instructions and tools change.
- Whoever replies without handing off gives the answer.

## When it should help

- **Good for:** many separate skills that don't fit in one prompt.
- **Poor fit when:** one agent can do the whole job. In our web benchmarks the first agent never handed off.

## What we changed

- **Roles.** Research, planning and report writing come from OpenAI's SDK docs. Our τ-bench runs use triage and store specialists instead.
- **Limit.** Handoffs stop after 8. Swarm has no limit by default.
- **Tools.** In the offline harness every agent has the same tools, so roles differ only by instructions.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): not run.
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): assistantbench 0.33; browsecomp 0.36; tau_retail 0.70.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns swarm_handoff --tasks logic_grid   # free, no model calls
```
