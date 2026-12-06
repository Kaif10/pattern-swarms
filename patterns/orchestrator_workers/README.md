# Orchestrator-workers (Anthropic multi-agent research system)

> A lead agent plans, saves its plan to memory, runs subagents in parallel with structured briefs, synthesises their condensed reports, and writes the final answer itself.

| | |
|---|---|
| **Built by** | Anthropic (Jeremy Hadfield, Barry Zhang, Kenneth Lien, Florian Scholz, Jeremy Fox, Daniel Ford) |
| **Primary source** | [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) (Jun 13 2025) |
| **Published evidence** | Internal research eval results |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 1 lead plus up to 20 subagents (`MAX_SUBAGENTS`). The prompt asks for at least one subagent; the code does not enforce a minimum. |
| **Runs agents in parallel?** | Yes. Several `run_subagent` calls in one lead turn run concurrently (at most 6 at a time, the harness's `max_parallel`), and the lead waits for all of them. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Orchestrator-workers (Anthropic research system), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The lead receives the task. It has the same file and Python tools as every agent, plus subagent and memory tools.
2. It judges how complex the task is and how many subagents it needs, using the article's effort-scaling rules.
3. It saves its plan to memory before starting any subagents.
4. In one turn it starts several subagents in parallel, each with a brief: objective, output format, tools and sources, boundaries.
5. Each subagent starts with a fresh context, works with the tools, and can write files in the shared directory.
6. Each returns a short, dense report, not its whole transcript, and names any files it wrote.
7. The lead synthesises the reports and saves a phase summary to memory.
8. If more is needed it starts another round of subagents, up to 20 in total for the run.
9. When it has enough, the lead writes the final answer itself, never through a subagent.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz orchestrator_workers`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

Anthropic built this system for the Research feature in Claude. The source describes it as "an orchestrator-worker pattern, where a lead agent coordinates the process while delegating to specialized subagents that operate in parallel" ([source](https://www.anthropic.com/engineering/multi-agent-research-system)). Open-ended research does not split into fixed steps ahead of time, so the decomposition is left to a model: in Anthropic's general definition of the pattern, "a central LLM dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results", and "subtasks aren't pre-defined, but determined by the orchestrator based on the specific input" ([Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)).

The core design decision is context separation. Each subagent works "in parallel with their own context windows" and returns condensed findings, so the lead sees only short reports, not every intermediate tool result. The lead saves its plan to Memory because "if the context window exceeds 200,000 tokens it will be truncated and it is important to retain the plan". After each round it decides whether more research is needed, and if so it "can create additional subagents or refine its strategy" (all quotes from the [primary source](https://www.anthropic.com/engineering/multi-agent-research-system)).

## Architecture

```mermaid
flowchart TD
    T["Task"] --> L["Lead agent<br/>plans, delegates, synthesises"]
    L -- "save_to_memory / read_memory" --> M[".swarm/memory.md<br/>plan and phase summaries<br/>lead only"]
    L -- "run_subagent brief<br/>parallel batch, up to 20 per run" --> S1["Subagent 1<br/>fresh context"]
    L -- "brief" --> S2["Subagent 2<br/>fresh context"]
    L -- "brief" --> S3["Subagent N<br/>fresh context"]
    S1 -- "condensed report" --> L
    S2 -- "condensed report" --> L
    S3 -- "condensed report" --> L
    S1 <--> W["Shared working directory<br/>list, read, write files, run Python"]
    S2 <--> W
    S3 <--> W
    L <--> W
    L -- "more work needed: next batch" --> L
    L --> A["Final answer<br/>written by the lead"]
```

Subagents never talk to each other or to the memory file. Their only channels are the brief they receive, the shared working directory, and the report they return.

## How a run works

1. **Lead created.** [`run`](pattern.py#L78) builds the lead with the [`LEAD`](pattern.py#L28) prompt and the standard harness tools (`list_files`, `read_file`, `write_file`, `run_python`) plus three extra tools: `save_to_memory`, `read_memory` and `run_subagent` ([pattern.py](pattern.py#L106-L116)). The task text is the lead's first message.
2. **Plan.** The `LEAD` prompt tells the lead to think through what the task needs, which parts are independent, how complex it is, how many subagents that calls for and each one's role, and to save this plan with `save_to_memory` before starting subagents. This ordering is a prompt instruction; the code does not check it.
3. **Memory.** [`save_to_memory`](pattern.py#L82) appends a note to [`MEMORY`](pattern.py#L26) (`.swarm/memory.md`) under a lock; [`read_memory`](pattern.py#L88) returns the whole file, or "(memory is empty)". The prompt also asks the lead to save a short summary of each finished phase.
4. **Effort scaling.** The prompt carries the source's scaling rules: one subagent with about 3 to 10 tool calls for a simple task, 2 to 4 subagents with about 10 to 15 calls each for a task with a few distinct parts, more than 10 for a broad task. It says to prefer fewer, more capable subagents, always use at least one, and do trivial steps itself.
5. **Delegate in parallel.** Each [`run_subagent`](pattern.py#L92) call takes a structured brief ([`BRIEF`](pattern.py#L75): `objective`, `background`, `output_format`, `tools_and_sources`, `boundaries`, all required). The prompt suggests 3 to 5 calls in one turn and asks that work other pieces depend on be run first. The harness ([`Agent.send`](../../src/swarmbench/core.py)) runs all tool calls of one turn concurrently through `ctx.parallel`, with at most `max_parallel` = 6 threads, and the lead's next turn starts only when all have returned.
6. **Cap.** Under the lock, `run_subagent` checks a run-wide counter. Once [`MAX_SUBAGENTS`](pattern.py#L25) (20) subagents have been created, further calls return "Subagent limit of 20 reached for this run; no subagent was created. Work with the reports you have." and no agent is started.
7. **Subagent work.** Each subagent is a fresh agent named `subagent-<n>` with the [`SUBAGENT`](pattern.py#L59) prompt and the same four file and Python tools (no memory, no `run_subagent`). It receives only the brief, formatted as Markdown sections. The prompt asks it to plan, set a rough tool-call budget (under 5 to about 15), start broad then narrow, run independent calls in parallel, evaluate each result, stop when it has what it needs, and write file outputs to the working directory and name them rather than pasting them.
8. **Report back.** The subagent's final message is the `run_subagent` tool result the lead sees: a condensed report in the requested format, with uncertain or conflicting points flagged.
9. **Synthesise or iterate.** The lead reads the reports critically, notes conflicts, and either starts more subagents (in a later turn) or stops. The number of rounds is not fixed.
10. **Stop and answer.** The run ends when the lead replies without calling a tool. That final message, which the prompt says the lead must write itself in the task's format, is the run's answer. Hard limits from the harness: 40 turns per agent (`max_turns`; on the last turn the agent is told to answer without more tools) and a token budget per run (`budget_tokens` = 2,000,000), both in [`core.py`](../../src/swarmbench/core.py).

## A run in sequence

```mermaid
sequenceDiagram
    participant U as Harness
    participant L as Lead
    participant M as Memory file
    participant S as Subagents
    participant W as Working directory
    U->>L: task
    L->>L: think through approach and subagent count
    L->>M: save_to_memory plan
    loop until the lead stops calling tools, max 40 turns
        par one turn of run_subagent calls, up to 6 at once
            L->>S: brief for subagent 1
            S->>W: list, read, write files, run Python
            S-->>L: condensed report 1
        and
            L->>S: brief for subagent 2
            S->>W: list, read, write files, run Python
            S-->>L: condensed report 2
        end
        L->>L: synthesise, note conflicts
        opt phase finished
            L->>M: save_to_memory phase summary
        end
        alt more work needed and fewer than 20 subagents created
            L->>L: plan next batch or refine strategy
        else enough to answer or diminishing returns
            L-->>U: final answer in the task's format
        end
    end
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Lead | The task, its own full conversation, every subagent's final report, the memory file, the working directory | `list_files`, `read_file`, `write_file`, `run_python`, `save_to_memory`, `read_memory`, `run_subagent` | Create more than 20 subagents in a run; see subagents' intermediate steps; steer a subagent once started |
| Subagent | Only its brief (objective, background, output format, tools and sources, boundaries) and the shared working directory | `list_files`, `read_file`, `write_file`, `run_python` | Read the task or the lead's context; read or write memory; create subagents; message other subagents |

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** The baseline is one agent in a tool loop with the same four tools. Here the work is split across separate contexts: subagents explore with their own context windows and the lead only receives their condensed reports. The source attributes much of the gain to spending more tokens: token usage "by itself explains 80% of the variance" in its BrowseComp analysis ([source](https://www.anthropic.com/engineering/multi-agent-research-system)).
- **Versus [agent_teams](../agent_teams/README.md).** Both have a lead that spawns helpers. In agent_teams, teammates share a task list with dependencies and message each other through a mailbox. Here subagents cannot communicate at all; all coordination passes through the lead's briefs and their reports.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md).** There, planners never implement and a separate judge decides whether to start a new cycle. Here one lead does planning, synthesis and the stop decision, may do trivial steps itself, and writes the final answer.
- **Versus [dual_ledger](../dual_ledger/README.md).** Magentic-One's orchestrator keeps explicit task and progress ledgers, picks one specialist per step and replans when it stalls. Here the lead keeps a free-form memory note and runs several general subagents at once.
- **Versus [single_writer_reviewer](../single_writer_reviewer/README.md).** There, one writer makes all changes and helpers are read-only. Here every subagent can write to the shared directory, and the lead is asked to set file boundaries in each brief to avoid clashes.

## When it should help, and when it should not

What the source says ([primary source](https://www.anthropic.com/engineering/multi-agent-research-system)):

- Result: "a multi-agent system with Claude Opus 4 as the lead agent and Claude Sonnet 4 subagents outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval."
- It was built for research, where the lead "spins up 3-5 subagents in parallel rather than serially", and reports that "These changes cut research time by up to 90% for complex queries".
- Cost: "agents typically use about 4× more tokens than chat interactions, and multi-agent systems use about 15× more tokens than chats."
- Poor fit: "some domains that require all agents to share the same context or involve many dependencies between agents are not a good fit for multi-agent systems today. For instance, most coding tasks involve fewer truly parallelizable tasks than research".
- Failure mode: "Early agents made errors like spawning 50 subagents for simple queries", which is why the prompt carries effort-scaling rules.
- Synchronous limits: "the lead agent can't steer subagents, subagents can't coordinate, and the entire system can be blocked while waiting for a single subagent to finish searching."

**Analysis (ours, not from the source).** Going by the source's own limits, this architecture should suit benchmark tasks that split into independent parts a subagent can do from a brief alone, and should help least on tasks where every step depends on the previous one or where all workers need the same full context. On small tasks the extra briefs, reports and synthesis add tokens without adding parallel work.

## How faithful this implementation is

Main deviations (full list in [SOURCE.md, section 4](SOURCE.md)):

- **No CitationAgent.** In the source it only adds citations without changing content; benchmark answers have a fixed format, so it is left out.
- **Same tools for everyone.** Web search and internal tools are replaced by the harness's file and Python tools, and search-specific prompt guidance is reworded as general advice.
- **One model for every agent.** The source used Claude Opus 4 as lead with Claude Sonnet 4 subagents; benchmark rules use one model and effort for all agents.
- **Harness limits instead of the source's.** No 200,000-token truncation, no spawning of fresh subagents near context limits, and no 20-tool-call termination for subagents; the harness's 40-turn limit per agent applies instead.
- **Hard subagent cap.** The source states "Never create more than 20 subagents unless strictly necessary" as a prompt rule; here 20 is also enforced in code.
- **Shared directory.** Subagents work in one directory with no forks; the instruction to name which files each subagent may change is our wording of the source's "clear task boundaries".
- **Benchmark adapter.** The lead's final message is the answer in the task's format, not a Markdown research report.
- **Prompts paraphrased and shortened** from the article and the cookbook prompts; domain-specific guardrails, date injection and internal-tool instructions are left out. SOURCE.md notes it could not verify that the cookbook prompts are exactly those used in production.

<details><summary>Prompt guidance carried over from the source</summary>

| Guidance in `LEAD` / `SUBAGENT` | Origin (per SOURCE.md) |
|---|---|
| Plan approach, complexity, subagent count and roles first | Article |
| Save the plan to memory; save summaries of completed phases | Article (main text and appendix) |
| Effort scaling: 1 subagent / 3-10 calls; 2-4 / 10-15; more than 10 | Article |
| Prefer fewer, more capable subagents; at least one; do trivial work yourself | Cookbook lead prompt |
| Brief = objective, output format, tools and sources, boundaries (+ background) | Article (four elements); cookbook adds background |
| Run 3 to 5 subagents in parallel; run blocking work first | Article; cookbook lead prompt |
| Never delegate the final answer | Cookbook lead prompt |
| Subagent: plan, start broad then narrow, parallel tool calls, evaluate each result | Article |
| Subagent tool-call budget from under 5 up to 15 | Cookbook subagent prompt |
| Condensed report, conflicts flagged; write files and report names | Article; cookbook subagent prompt |

</details>

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `MAX_SUBAGENTS` | `20` | Number from the cookbook lead prompt ("Never create more than 20 subagents unless strictly necessary"); enforcing it as a hard cap is our choice |
| `MEMORY` | `".swarm/memory.md"` | Our choice; the source does not say how Memory is stored |
| Subagents per parallel batch | "typically 3 to 5" in the prompt; harness runs at most 6 at once | Prompt number from the article; the limit of 6 is the harness's `max_parallel` |
| Research rounds | No fixed number; the lead decides | The article gives no number; bounded by the 40-turn harness limit and `MAX_SUBAGENTS` |
| `LEAD`, `SUBAGENT` | System prompts | Paraphrased and shortened from the article and the cookbook prompts (see the table above) |
| `BRIEF` | `objective`, `background`, `output_format`, `tools_and_sources`, `boundaries` | Article lists four; `background` from the cookbook prompts |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.85.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): tau_retail 0.85.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.00; crafting 0.00; multi_doc 0.00; scheduling 0.93, 5.9× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns orchestrator_workers --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns orchestrator_workers --tasks logic_grid --max-cost 0.02
```

## Further reading

- [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system): the architecture, prompt-engineering lessons, evaluation results, the CitationAgent, and the appendix on memory and filesystem outputs.
- [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): the orchestrator-workers workflow definition and when it fits.
- [Cookbook example prompts](https://github.com/anthropics/anthropic-cookbook/tree/main/patterns/agents/prompts): `research_lead_agent.md`, `research_subagent.md` and `citations_agent.md`, the example prompts the article links to.
- [`SOURCE.md`](SOURCE.md): mechanism-by-mechanism mapping, parameters, deviations and what could not be verified.
