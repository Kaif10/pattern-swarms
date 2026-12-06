# Single writer with clean-context reviewer (Cognition / Devin)

> One agent makes every change; other agents only contribute information: read-only helpers answer questions one at a time, and a fresh reviewer that never sees the task reviews the diff, after which the writer filters the findings and fixes the ones it keeps.

| | |
|---|---|
| **Built by** | Cognition (makers of Devin); both posts by Walden Yan |
| **Primary sources** | [Don't Build Multi-Agents](https://cognition.com/blog/dont-build-multi-agents) (2025.06.12) and [Multi-Agents: What's Actually Working](https://cognition.com/blog/multi-agents-working) (2026.04.22) |
| **Published evidence** | Production statistics for the reviewer (bugs caught per PR) |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 1 writer, up to 8 helpers (`MAX_HELPERS`) and 1 to 3 reviewers (one new reviewer per round, `MAX_ROUNDS`): at most 12 |
| **Runs agents in parallel?** | No. Helpers are serialised by a lock even when the writer calls `investigate` several times in one turn, the writer waits for each helper, and reviewers run after the writer, one per round. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of One writer, a clean-context reviewer (Cognition), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. A snapshot of the workspace is taken. The writer gets the task and is the only agent with tools that can change files.
2. It can ask read-only helpers well-defined questions. They answer one at a time and the writer waits for each.
3. The writer does all the work itself and gives its final answer.
4. A reviewer with a clean context gets only the diff and the final answer. It never sees the task or the writer's reasoning.
5. It reports findings: logic errors, missing edge cases, and things the instructions themselves may have got wrong.
6. The writer filters each finding against its own context, keeping or rejecting it, then fixes what it kept.
7. Review repeats with a fresh reviewer until there are no findings, nothing is kept, or 3 rounds have run.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz single_writer_reviewer`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

In the 2025 post, Cognition says "We'll work our way up to the following principles:" ([source](https://cognition.com/blog/dont-build-multi-agents)):

1. "Share context, and share full agent traces, not just individual messages"
2. "Actions carry implicit decisions, and conflicting decisions carry bad results"

From these it recommends one agent: "The simplest way to follow the principles is to just use a single-threaded linear agent:" ... "Here, the context is continuous." Subagents are acceptable when they only answer questions: "the subtask agent is usually only tasked with answering a question, not writing any code", and "The benefit of having a subagent in this case is that all the subagent's investigative work does not need to remain in the history of the main agent, allowing for longer traces before running out of context." The post's conclusion for that year: "it is evident that in 2025, running multiple agents in collaboration only results in fragile systems."

The 2026 post reports "a narrower class of patterns" that does work: "setups where multiple agents contribute intelligence to a task while writes stay single-threaded", and "multi-agent systems work best today when writes stay single-threaded and the additional agents contribute intelligence rather than actions." Its worked example is the code-review loop: Devin writes, Devin Review reviews with a completely clean context, looking only at the diff and without the spec, and the post asks whether Devin can "properly use its broader context of user instructions, decisions, etc. to filter the bugs that come back from Devin Review" ([source](https://cognition.com/blog/multi-agents-working)). The two "natively iterate against one another".

## Architecture

```mermaid
flowchart TD
    T["Task"] --> WR["Writer<br/>one continuous conversation<br/>sees the task and everything it did"]
    subgraph BOUND["Single-writer boundary"]
        WS["Graded workspace<br/>files"]
    end
    WR -- "list, read, write files, run Python" --> WS
    WR -- "investigate question<br/>one helper at a time, max 8" --> H["Helper N<br/>fresh context<br/>sees only the question"]
    H -- "final message only" --> WR
    H -. "list, read only" .-> WS
    WR --> D["Unified diff vs snapshot<br/>taken before the writer started<br/>plus the final answer"]
    D --> RV["Reviewer N<br/>fresh each round<br/>no task, no writer context"]
    RV -. "list, read only" .-> WS
    RV -- "findings: problem, evidence" --> F["Writer filters<br/>keep or reject each finding"]
    F -- "something kept: fix, restate answer<br/>next round, max 3" --> D
    F -- "nothing kept" --> A["Final answer"]
    RV -- "no findings" --> A
```

Solid arrows into the workspace are writes; dotted arrows are read-only access. Only the writer holds `write_file` and `run_python`.

## How a run works

1. **Read-only tool set.** [`run`](pattern.py#L103) filters the harness tools down to [`READ_ONLY`](pattern.py#L60) (`list_files`, `read_file`). This list is what helpers and reviewers get, so the single-writer rule is enforced in code, not only in prompts.
2. **Snapshot.** `ctx.workspace.snapshot()` records every file before the writer starts ([pattern.py](pattern.py#L106)). All later diffs are taken against this snapshot.
3. **Writer created.** One agent, `writer`, with the [`WRITER`](pattern.py#L24) prompt (the shared solver prompt plus a paragraph saying it is the only agent that can change anything) and the full harness tools (`list_files`, `read_file`, `write_file`, `run_python`) plus `investigate` ([pattern.py](pattern.py#L107)). It receives the task and works until it gives a final message ([pattern.py](pattern.py#L108)).
4. **Helpers on demand.** [`_investigate_tool`](pattern.py#L82) builds `investigate(question)`. Each call creates a fresh agent `helper-<n>` with the [`HELPER`](pattern.py#L31) prompt and the read-only tools; it sees only the question and returns only its final message. A `threading.Lock` makes helpers run one at a time ([pattern.py](pattern.py#L84)). After [`MAX_HELPERS`](pattern.py#L61) (8) calls, the tool returns "No helpers left for this task. Look into it yourself."
5. **Review round.** For `rnd` in 1..[`MAX_ROUNDS`](pattern.py#L62) (3), a new agent `reviewer-<rnd>` is created with the [`REVIEWER`](pattern.py#L37) prompt and read-only tools ([pattern.py](pattern.py#L110)). It is sent the diff from [`_diff`](pattern.py#L66) (unified diff of the whole workspace against the snapshot, cut at [`DIFF_LIMIT`](pattern.py#L63) = 20,000 chars) and the writer's current final answer, never the task. It returns JSON matching [`REVIEW`](pattern.py#L58): a list of `{problem, evidence}`.
6. **Stop if clean.** If the findings list is empty, the loop ends ([pattern.py](pattern.py#L114-L115)).
7. **Writer filters.** The findings are numbered and sent to the writer's own conversation with the [`FILTER`](pattern.py#L46) prompt. It answers with [`DECISIONS`](pattern.py#L59): `{finding, keep, reason}` per finding ([pattern.py](pattern.py#L119)). The prompt says to keep only real, in-scope problems and not to change anything yet.
8. **Stop if nothing kept.** If no decision has `keep` true, the loop ends rather than re-reviewing an unchanged result ([pattern.py](pattern.py#L120-L121)).
9. **Fix.** Otherwise the writer gets the [`FIX`](pattern.py#L54) message: fix the kept findings and restate the complete final answer in the task's format. That reply becomes the new answer (the old one is kept if the reply is empty) ([pattern.py](pattern.py#L122)). The next round starts with a new reviewer.
10. **Answer.** The run returns the latest answer ([pattern.py](pattern.py#L123)). After the third fix there is no further review. Harness limits also apply: 40 turns per agent conversation and a token budget per run ([`core.py`](../../src/swarmbench/core.py)).

## A run in sequence

```mermaid
sequenceDiagram
    participant P as Pattern
    participant W as Writer
    participant H as Helper
    participant FS as Workspace
    participant R as Reviewer
    P->>FS: snapshot before work
    P->>W: task
    loop as needed, max 8 helpers in the run
        W->>H: investigate question
        H->>FS: list and read files
        H-->>W: final message
    end
    W->>FS: write files, run Python
    W-->>P: final answer
    loop review rounds, max 3
        P->>R: diff vs snapshot plus final answer, no task
        R->>FS: list and read files
        R-->>P: findings
        alt no findings
            P-->>P: stop
        else findings returned
            P->>W: FILTER prompt with numbered findings
            W-->>P: keep or reject each, with reason
            alt nothing kept
                P-->>P: stop
            else at least one kept
                P->>W: FIX prompt
                W->>FS: apply fixes
                W-->>P: restated final answer
            end
        end
    end
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Writer | The task, its whole conversation (work, helper answers, review findings), the workspace | `list_files`, `read_file`, `write_file`, `run_python`, `investigate` | Run helpers in parallel; use more than 8 helpers; see the reviewer's reasoning (only its findings) |
| Helper | Only the writer's question and the workspace | `list_files`, `read_file` | Change files or run code; see the task or the writer's context; call other helpers |
| Reviewer | Only the diff against the starting snapshot, the writer's latest final answer, and the workspace | `list_files`, `read_file` | See the task, the writer's reasoning or earlier review rounds; change files or run code; decide which findings get fixed |

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** The writer is close to the baseline: one agent with the same four tools working on the task. The additions are read-only helpers that keep investigation out of the writer's context, and a review loop by agents that share none of its context.
- **Versus [planner_generator_evaluator](../planner_generator_evaluator/README.md).** Both pair one builder with a separate checker in a loop. There, a planner writes a spec, and a sceptical evaluator scores the result against criteria and thresholds and sends it back on failure. Here there is no planner, the reviewer is deliberately not given the task or a spec, and the writer, not the reviewer, decides which findings to act on.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md).** Both have a main agent that delegates to fresh-context subagents. There, subagents run in parallel and can write to the shared directory. Here helpers can only read, and run one at a time.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md) and [claim_board](../claim_board/README.md).** Those run several agents that each write code in parallel (isolated workers, or leaderless agents claiming work through lock files). This architecture is built around the source's argument against parallel writers.
- **Versus [agent_teams](../agent_teams/README.md).** Teammates share a task list and message each other, and each can act. Here no agent other than the writer can act, and helpers and reviewers never talk to each other.

## When it should help, and when it should not

What the sources say:

- **Against parallel writers.** "Actions carry implicit decisions, and conflicting decisions carry bad results"; on parallel subagents: "if they were to run multiple parallel subagents, they might give conflicting responses, resulting in the reliability issues we saw with our earlier examples of agents" ([2025 post](https://cognition.com/blog/dont-build-multi-agents)).
- **Why a clean-context reviewer.** "we found this technique to work best when the coding and review agents do not share any context beforehand." Without the spec the reviewer "is forced to reason backward from the implementation without the spec, and can openly question things which the original agent might have overlooked due to errors in user instruction (ex. a user telling the agent to implement an insecure pattern)" ([2026 post](https://cognition.com/blog/multi-agents-working)).
- **Result.** "even on PRs written by Devin, Devin Review catches an average of 2 bugs per PR, of which roughly 58% are severe (logic errors, missing edge cases, security vulnerabilities)." ([2026 post](https://cognition.com/blog/multi-agents-working))
- **Why filtering matters.** Filtering with the writer's broader context "is key to preventing looping, disobeying the user, doing work that is out of scope, and so on. We found that with some dedicated prompting, models today can make reasonable judgment calls here" ([2026 post](https://cognition.com/blog/multi-agents-working)).
- **Stated limits.** "Often the system will loop through multiple code-review cycles, finding new bugs each time (which isn't always great since it can take a while)." "Takeaways: clean context leads to a notable improvement in capabilities when using a generator-verifier loop. But clear communication and synthesis with the overall context is important for a cohesive experience." "The open problems are all communication problems." ([2026 post](https://cognition.com/blog/multi-agents-working))

**Analysis (ours, not from the sources).** The reviewer only adds value when the writer's first answer has mistakes that can be found from the work itself, so tasks where the diff or answer shows a checkable error should benefit most. On answer-only tasks with no file changes the reviewer sees only the final answer and has little to reason backward from. Each round costs a reviewer, a filter step and a fix, so on easy tasks the loop mostly adds tokens. Because helpers are read-only and sequential, the architecture gains no wall-clock speed from parallelism; any gain has to come from the review loop and from keeping investigation out of the writer's context.

## How faithful this implementation is

Main deviations (full list in [SOURCE.md, section 4](SOURCE.md)):

- **Reviewer also sees the final answer (benchmark adapter).** The source's reviewer looks "only" at the diff. Answer-only tasks produce no diff, so the answer is passed as part of the implementation. The task (the spec) is still withheld.
- **Writer restates the final answer after fixing (benchmark adapter),** so the run ends in the task's format.
- **Filtering split into two prompts** (decide, then fix) so the loop can tell whether anything was kept. The source says only "some dedicated prompting"; Cognition's actual prompt is not published.
- **Smart Friend omitted (one-model rule).** It depends on a primary model consulting a stronger or different model; the benchmark uses one model for every agent.
- **Manager/child delegation omitted.** The source presents it as a look ahead, and its children execute, so they would be additional writers.
- **Domain mappings.** A PR diff becomes a unified diff of the workspace; code search subagents become file-reading helpers; web search and Deepwiki subagents, human involvement, the "communication bridge" and context compression are left out.
- **Caps and choices not in the source.** `MAX_ROUNDS`, `MAX_HELPERS`, a fresh reviewer each round, and read-only tools for helpers and reviewers. Neither post says whether Devin Review runs code or tests, or whether the reviewer persists across cycles (SOURCE.md, section 6).

<details><summary>Small behaviours of the code worth knowing</summary>

- "Do not change anything yet" in `FILTER` is a prompt instruction. The writer keeps its full tool set during the filter step, so the code does not prevent writes there.
- The lock serialises helpers with each other, but the harness runs all tool calls of one writer turn concurrently, so a writer `read_file` or `write_file` issued in the same turn as an `investigate` call can run while the helper works.
- In later rounds the diff is still taken against the original snapshot, so each new reviewer sees all changes so far, not only the latest fixes.
- If the reviewer's or writer's JSON cannot be parsed, it is treated as an empty list, which ends the loop.

</details>

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `MAX_ROUNDS` | `3` | Our choice, safety cap. The source loops "through multiple code-review cycles" with no stated limit |
| `MAX_HELPERS` | `8` | Our choice, safety cap. The sources give no number |
| `DIFF_LIMIT` | `20_000` chars | Our choice; same as the harness's tool output limit |
| `READ_ONLY` | `("list_files", "read_file")` | From the sources' read-only subagents ("not writing any code", "“readonly” subagents"); leaving out `run_python` is our choice, since neither post says whether helpers or the reviewer run code |
| `REVIEW` | `findings: [{problem, evidence}]` | Our choice; the source gives no schema |
| `DECISIONS` | `decisions: [{finding, keep, reason}]` | Our choice, implementing the source's filtering step |
| `WRITER`, `HELPER`, `REVIEWER`, `FILTER`, `FIX` | Prompts | Paraphrased from the two posts (see the mechanism table in [SOURCE.md](SOURCE.md)); `FIX` is a benchmark adapter |
| Helpers one at a time | lock in `_investigate_tool` | From the 2025 post |
| Fresh reviewer each round; stop on no findings or nothing kept | in `run` | Our choices (SOURCE.md, section 3) |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.00; crafting 0.00; multi_doc 0.80; scheduling 0.00, 3.6× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns single_writer_reviewer --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns single_writer_reviewer --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Don't Build Multi-Agents](https://cognition.com/blog/dont-build-multi-agents): the two principles, the argument against parallel agents, the single-threaded linear agent, read-only subagents, and optional context compression.
- [Multi-Agents: What's Actually Working](https://cognition.com/blog/multi-agents-working): the "writes stay single-threaded" update, the Devin / Devin Review loop and its statistics, Smart Friend, and the manager/child look ahead.
- [`SOURCE.md`](SOURCE.md): mechanism-by-mechanism mapping with exact quotes, parameters, deviations and what could not be verified.
