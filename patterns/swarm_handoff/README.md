# Swarm handoffs (OpenAI Swarm / Agents SDK)

> There is no supervisor: the active agent hands the whole conversation to another agent by calling a `transfer_to_<agent>` tool, and the agent that replies without handing off gives the answer.

| | |
|---|---|
| **Built by** | OpenAI (Swarm, then the Agents SDK). Benchmarked as the "swarm" architecture by LangChain (Will Fu-Hinthorn, June 10, 2025) |
| **Primary sources** | [Swarm README](https://github.com/openai/swarm), [Agents SDK: Handoffs](https://openai.github.io/openai-agents-python/handoffs/), [Agents SDK: Orchestrating multiple agents](https://openai.github.io/openai-agents-python/multi_agent/), [LangChain: Benchmarking multi-agent architectures](https://www.langchain.com/blog/benchmarking-multi-agent-architectures) |
| **Published evidence** | Third-party benchmark by LangChain on τ-bench retail (charts only, no numbers in the text) |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 3 roles (Research, Planning, Report writing). A new agent instance is built for each turn of control, so a run has 1 to 9 instances (`MAX_HANDOFFS` + 1). |
| **Runs agents in parallel?** | No. Exactly one agent is active at a time. Within one agent turn, the harness runs that turn's tool calls concurrently. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Handoffs: agents pass one conversation (OpenAI Swarm), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. There is no supervisor. The task becomes the first message of one conversation that every agent will share.
2. The Research agent is active first. It works with the tools, adding its turns and tool results to the conversation.
3. It calls transfer_to_planning_agent. Control switches the moment the tool result is recorded.
4. The Planning agent continues the identical conversation. Only the instructions change; nothing is summarised or added.
5. It hands off to the Report writing agent the same way.
6. Whichever agent replies without handing off gives the final answer. After 8 transfers, transfers refuse.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz swarm_handoff`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

Swarm is built from two primitives, agents and handoffs. In the README's words: "An `Agent` encompasses `instructions` and `tools`, and can at any point choose to hand off a conversation to another `Agent`." A handoff is just a function the model calls. When it returns an agent, "execution will be transferred to that `Agent`", and "the `system` prompt will change, but the chat history will not" ([Swarm README](https://github.com/openai/swarm)). The Agents SDK keeps the idea: handoffs "are represented as tools to the LLM" named `transfer_to_<agent_name>`, and "it's as though the new agent takes over the conversation, and gets to see the entire previous conversation history" ([Handoffs](https://openai.github.io/openai-agents-python/handoffs/)). No supervisor exists. The run ends when the active agent replies without calling a function.

What defines the pattern is what crosses a handoff: the entire conversation, unchanged. Nothing is summarised, briefed or filtered. Only the system prompt (the active agent's instructions) changes. OpenAI calls Swarm "an educational resource for developers curious to learn about multi-agent orchestration". It says "Approaches similar to Swarm are best suited for situations dealing with a large number of independent capabilities and instructions that are difficult to encode into a single prompt." Swarm "is now replaced by the OpenAI Agents SDK, which is a production-ready evolution of Swarm" ([Swarm README](https://github.com/openai/swarm)).

## Architecture

```mermaid
flowchart LR
    T["Task<br/>first and only user message"] --> R
    R["Research agent<br/>entry agent"]
    P["Planning agent"]
    W["Report writing agent"]
    R -- "transfer_to_planning_agent" --> P
    R -- "transfer_to_report_writing_agent" --> W
    P -- "transfer_to_research_agent" --> R
    P -- "transfer_to_report_writing_agent" --> W
    W -- "transfer_to_research_agent" --> R
    W -- "transfer_to_planning_agent" --> P
    H["One shared message history<br/>every assistant turn, tool call and result"]
    R -.- H
    P -.- H
    W -.- H
    R -- "reply without a handoff" --> A["Answer"]
    P -- "reply without a handoff" --> A
    W -- "reply without a handoff" --> A
```

Every agent has the same four workspace tools plus the transfer tools. Only one agent is active at a time, and whichever agent is active reads and appends to the same history list.

## How a run works

1. **Setup.** [`run`](pattern.py#L55) starts with an empty `messages` list. The active agent is the first entry of [`AGENTS`](pattern.py#L21), the Research agent. The task text is the only message the pattern ever writes.
2. **Build the active agent.** On each hop (at most [`MAX_HANDOFFS`](pattern.py#L48) + 1 = 9) a fresh agent is created ([pattern.py#L80](pattern.py#L80)). Its system prompt is [`SYSTEM`](pattern.py#L40), a paraphrase of the Agents SDK's `RECOMMENDED_PROMPT_PREFIX`, with the role's instructions from `AGENTS` filled in. Its tools are the harness's workspace tools (`ctx.tools()`) plus three handoff tools ([pattern.py#L76](pattern.py#L76)).
3. **Handoff tools.** There is one no-argument tool per agent, including the active one. [`tool_name`](pattern.py#L51) names it, for example `transfer_to_planning_agent`. Its description follows the SDK default: "Handoff to the {name} agent to handle the request." plus a one-line `handoff_description`.
4. **Share the history.** `agent.messages = messages` ([pattern.py#L83](pattern.py#L83)) gives the new agent the same list object, so it sees every earlier assistant turn, tool call and tool result exactly as they were recorded.
5. **The agent works.** `agent.send(user_turn)` runs the harness's tool loop. The agent may read files, run code and write files for several turns.
6. **A handoff call.** When the agent calls a transfer tool, the inner function in [`transfer`](pattern.py#L63) does one of three things:
   - target is the active agent: returns "You are already the {target} agent." and the loop continues;
   - the cap is reached (`enabled` is false): returns "Handoffs are no longer available. Answer the request yourself." and the loop continues;
   - otherwise: calls `Agent.end_turn()` and returns `json.dumps({"assistant": target})`, the Swarm and SDK transfer message. The harness appends that tool result to the history and then stops the agent's loop ([`core.py`](../../src/swarmbench/core.py)), so control switches on the tool result.
7. **Pick the target.** [`_last_transfer`](pattern.py#L95) inspects the last assistant turn. If it contains several valid transfer calls, the last one wins, following Swarm's rule. Transfers to the active agent and all transfers at the cap are not counted.
8. **Continue on the identical history.** `send()` always appends a user message. To hand over without adding text, the pattern pops the final message (the tool results) and passes its content to the next agent's `send()`, which appends it back unchanged ([pattern.py#L90](pattern.py#L90)). The new agent then makes the next completion.
9. **Answer.** If an agent's turn ends without a valid transfer, its final text is returned as the run's answer ([pattern.py#L87](pattern.py#L87)). The prompt tells every agent that a reply without a handoff "goes directly to the user and ends the work".
10. **Cap.** After 8 handoffs, the ninth agent's transfer tools all refuse, so it must answer itself. Harness limits also apply: 40 turns per agent (`max_turns`) and a per-run token budget, both in [`core.py`](../../src/swarmbench/core.py).

## A run in sequence

```mermaid
sequenceDiagram
    participant U as Task and answer
    participant H as Shared history
    participant R as Research agent
    participant P as Planning agent
    participant W as Report writing agent
    U->>H: task as the first user message
    H->>R: full history, Research instructions
    loop workspace tool calls
        R->>H: assistant turn with tool calls, then tool results
    end
    R->>H: call transfer_to_planning_agent
    H-->>H: tool result assistant = Planning agent
    Note over R: end_turn stops the loop on this tool result
    H->>P: same history, Planning instructions
    P->>H: call transfer_to_report_writing_agent
    H-->>H: tool result assistant = Report writing agent
    Note over P: control switches on the tool result
    H->>W: same history, Report writing instructions
    alt reply without a handoff
        W->>U: final text is the answer
    else handoff cap reached after 8 transfers
        W->>H: call transfer_to_research_agent
        H-->>W: Handoffs are no longer available. Answer the request yourself.
        W->>U: final text is the answer
    end
```

In this two-handoff run the cap branch could not actually happen, since the cap applies only to the ninth agent. It is shown to illustrate what the last agent sees once 8 transfers have occurred.

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Research agent (entry) | The whole shared history plus its own instructions: plan how to tackle the task, search and read files, run code for data analysis | List, read and write files, run Python. Transfer to Planning or Report writing agent | Transfer to itself (the tool refuses). Transfer once the cap is reached |
| Planning agent | The whole shared history plus its instructions: "a specialist that is great at planning" | Same workspace tools as every agent. Transfer to Research or Report writing agent | Transfer to itself. Transfer once the cap is reached |
| Report writing agent | The whole shared history plus its instructions: "a specialist that is great at report writing" | Same workspace tools as every agent. Transfer to Research or Planning agent | Transfer to itself. Transfer once the cap is reached |

Every role ends the run by replying without a handoff. In this benchmark the roles differ only by instructions, not by tools.

## What makes it different

- **Versus the single-agent baseline** (`single_agent`, one agent in a tool loop): the history is just as continuous as a single agent's, since nothing is dropped or summarised at a handoff. What changes is that the system prompt switches between role instructions, and the model chooses when to switch. Every agent here has the same tools as the baseline, so the difference is the role instructions and the transfer mechanism.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md)** (supervisor / agents-as-tools): there a lead agent keeps control, calls subagents with written briefs, and receives their condensed reports. Here no agent keeps control. Control passes, and the receiver gets the whole history rather than a brief. The Agents SDK draws the same line: handoffs fit "When you want the specialist to respond directly, keep prompts focused, or have the handoff switch the active instructions without requiring the manager to narrate the result" ([multi_agent](https://openai.github.io/openai-agents-python/multi_agent/)). LangChain's benchmark compares exactly these two shapes, swarm and supervisor (see below).
- **Versus [claim_board](../claim_board/README.md)**: both have no leader, but claim_board runs several agents at once on separate clones that coordinate through git lock files. Here only one agent is ever active, and coordination happens entirely through the one shared conversation.
- **Versus [single_writer_reviewer](../single_writer_reviewer/README.md)**: that pattern deliberately gives its reviewer a clean context that sees only the diff. Here every agent inherits the full context by design.

## When it should help, and when it should not

**What the sources say**

- OpenAI says Swarm-like approaches "are best suited for situations dealing with a large number of independent capabilities and instructions that are difficult to encode into a single prompt" ([Swarm README](https://github.com/openai/swarm)). The SDK suggests: "Use handoffs when routing itself is part of the workflow and you want the chosen specialist to own the remainder of the current turn." It also notes that "orchestrating via code makes tasks more deterministic and predictable, in terms of speed, cost and performance" ([multi_agent](https://openai.github.io/openai-agents-python/multi_agent/)).
- LangChain ran "the first 100 examples from τ-bench's retail domain's test split, providing increasing number of distractor environments", where each added environment had "19 distinct tools" and a "wiki". They "used gpt-4o as the model for all these experiments." Their findings ([LangChain](https://www.langchain.com/blog/benchmarking-multi-agent-architectures)):
  - "We see that the swarm architecture slightly outperforms supervisor architecture across the board."
  - "We see that the single agent uses consistently more tokens as the number of distractor domains grows, while supervisor and swarm remain flat."
  - "We can see that supervisor consistently uses more tokens than swarm."
  - "Why don’t swarm and supervisor perform as well as single agent when there is a single distractor domain? Most of the main errors were due to “translation” mistakes and degraded performance with additional context (from the handoffs)."
- LangChain's caveats: "This tests the “best-case performance”"; "Very little coordination is required in practice to pass a test case"; "Right now, all questions only require a single sub agent to respond." On the architecture's limit: "This requires each sub-agent knowing all other agents in the architecture." The results are in charts, and the text gives no numbers.

**What this benchmark tests**

In this benchmark every agent has the same four workspace tools. The benefit the sources describe, splitting many tools and instructions across specialists so that no single prompt carries them all, is therefore absent. This benchmark tests the handoff mechanism among instruction-only roles, not tool partitioning ([SOURCE.md, deviation 1](SOURCE.md)).

<details><summary>Analysis (ours, not from the sources)</summary>

- Because the full history crosses every handoff, context grows much as it does for a single agent. LangChain's flat token use for swarm was measured with distractor domains that each had their own tools and wiki. One plausible reason for it, which the post as quoted in SOURCE.md does not state, is that each sub-agent carries only its own domain. That kind of saving has no counterpart here, because there is nothing domain-specific to leave out.
- LangChain attributes some errors to "degraded performance with additional context (from the handoffs)". Each handoff here adds a transfer call and its tool result to the history, so frequent transfers may add a little context without adding new information.
- Whether role-only specialists (planning, report writing) help on these tasks is an open question this benchmark can answer. The sources give no evidence either way for instruction-only roles.

</details>

## How faithful this implementation is

The mechanics follow the sources closely: one no-argument `transfer_to_<agent>` tool per destination, the SDK's default tool description, the `{"assistant": name}` transfer result, a switch right after the tool results, the unchanged shared history, last-handoff-wins, and a reply without a function call ending the run. The main deviations:

1. **Specialists cannot differ in tools.** The benchmark gives every agent the same tools, so the roles differ only by instructions.
2. **No triage agent.** The sources' main examples route customer requests to domain specialists. A benchmark task has no domains to route among, so the roles come from the SDK's other example: a research agent that hands off to planning and report-writing specialists.
3. **Hard cap of 8 handoffs**, after which transfers are disabled (following the SDK's `is_enabled` idea). Swarm's `max_turns` defaults to unlimited.
4. **Every agent is offered every transfer tool** (an API-compatibility measure, not from the sources). Transfers to itself, and all transfers at the cap, refuse instead of switching. The set of transfers that actually change the active agent is the same as in the sources.
5. **Tool calls within a turn run concurrently**, where Swarm runs them in order. The chosen target is still the last transfer call in the turn.

The full list, with quotes, is in [SOURCE.md](SOURCE.md) section 4.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `AGENTS` | Research agent, Planning agent, Report writing agent | From the Agents SDK research-agent example; choosing that example over triage is our choice |
| Entry agent | Research agent (first key of `AGENTS`) | Our choice |
| `SYSTEM` | Handoff-aware prompt plus the role's instructions | Paraphrase of the SDK's `RECOMMENDED_PROMPT_PREFIX` and handoff docs, plus the benchmark's answer-format rule |
| `MAX_HANDOFFS` | 8 | Our choice. Swarm's `run()` has `max_turns`, default `float("inf")` |
| Handoff tool name | `transfer_to_<agent_name>` (`tool_name`) | SDK default naming |
| Handoff tool arguments | none | Swarm example functions and SDK handoffs without `input_type` |
| Handoff topology | full mesh | LangChain's description of swarm |
| `CATEGORY` | `"swarm"` | Repo label |
| Per-agent turn limit | 40 (harness `max_turns`) | Harness default, shared by all patterns |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.90.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.95.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.87; crafting 0.00; multi_doc 1.00; scheduling 0.00, 1.1× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns swarm_handoff --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns swarm_handoff --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Swarm README](https://github.com/openai/swarm): the two primitives (agents and handoffs), the run loop, the rules for multiple function calls, and where OpenAI says the approach fits.
- [Agents SDK: Handoffs](https://openai.github.io/openai-agents-python/handoffs/): handoffs as tools, `transfer_to_<agent_name>` naming, `is_enabled`, input filters, and the recommended handoff prompt.
- [Agents SDK: Orchestrating multiple agents](https://openai.github.io/openai-agents-python/multi_agent/): handoffs compared with agents-as-tools and code orchestration, and the research-agent example this implementation's roles come from.
- [LangChain: Benchmarking multi-agent architectures](https://www.langchain.com/blog/benchmarking-multi-agent-architectures): the swarm and supervisor comparison on τ-bench retail with distractor domains, with charts and caveats.
- [SOURCE.md](SOURCE.md): the provenance record for this implementation, with every mechanism, parameter and deviation mapped to the sources.
