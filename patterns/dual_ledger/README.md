# Magentic-One: dual ledger

> An Orchestrator keeps a task ledger (facts and plan) in an outer loop and a five-question progress ledger in an inner loop, picks one specialist per step, and rewrites the plan and clears every agent's context when the team stalls.

| | |
|---|---|
| **Built by** | Microsoft Research AI Frontiers (Fourney et al.), on AutoGen |
| **Primary source** | [Magentic-One: A Generalist Multi-Agent System for Solving Complex Tasks](https://arxiv.org/abs/2411.04468) (arXiv 2411.04468) and its [open-source code](https://aka.ms/magentic-one) |
| **Published evidence** | Benchmark results (GAIA, AssistantBench, WebArena) and ablations |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 1 Orchestrator + 3 specialists: FileSurfer and Coder (LLM agents) and ComputerTerminal (no model call). Each Orchestrator step (initial planning, each progress ledger, each re-plan, the final answer) and each specialist turn is a fresh harness conversation. |
| **Runs agents in parallel?** | No. Exactly one specialist speaks per step. (Inside a FileSurfer turn the harness runs the tool calls of one model response concurrently.) |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Magentic-One: task and progress ledgers (Microsoft), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. Outer loop: the Orchestrator surveys the facts (given, to look up, to derive, educated guesses) and writes a plan.
2. The task ledger is broadcast to the shared thread that every agent sees.
3. Inner loop: before every step it answers five questions. Done? Looping? Progressing? Who speaks next? What instruction?
4. It asks FileSurfer to read a file. The file's contents are FileSurfer's reply.
5. The Coder writes a Python code block. It runs nothing itself.
6. ComputerTerminal, which has no model, runs the latest code block and posts the output.
7. No progress, or the team is looping: the stall counter goes up.
8. Above 2 stalls it re-plans: updates the facts, explains the root cause, writes a new plan. Every agent's context is cleared.
9. When the ledger says the request is satisfied, the Orchestrator reviews the thread and writes the final answer.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz dual_ledger`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

The authors set out to build "a generalist multi-agent system for solving complex tasks" (the paper's title). Their design separates *knowing what to do* from *doing it*: the Orchestrator "knows what to do, but cannot directly act" ([paper](https://arxiv.org/abs/2411.04468)), and four specialists act (WebSurfer, FileSurfer, Coder, ComputerTerminal). The Orchestrator's planning is written into two structured records. The **task ledger** is built first: given or verified facts, facts to look up, facts to derive and educated guesses, and only then a plan. The plan "serves more as a hint for step-by-step execution – neither the Orchestrator nor the other agents are required to follow it exactly" ([paper](https://arxiv.org/abs/2411.04468)).

The **progress ledger** is answered before every step. It asks whether the request is done, whether the team is looping, whether it is making progress, who should speak next and with what instruction. A stall counter rises when the team loops or stops progressing. When it exceeds the threshold ("≤ 2 in our experiments"), the Orchestrator reflects, updates the facts and plan, and "we force all agents to clear their contexts and reset their states after each plan update" ([paper](https://arxiv.org/abs/2411.04468)). The paper's ablation found that "without the full ledgers, performance drops by 31%".

## Architecture

```mermaid
flowchart TD
    T["Task"] --> F
    subgraph OUTER["Outer loop - task ledger"]
        F["Facts pre-survey<br/>FACTS_PROMPT"] --> P["Plan<br/>PLAN_PROMPT"]
        P --> L["Broadcast task ledger<br/>thread reset to this one message"]
        U["Update facts, explain root cause,<br/>new plan<br/>FACTS_UPDATE_PROMPT + PLAN_UPDATE_PROMPT"] --> L
    end
    subgraph INNER["Inner loop - progress ledger"]
        PL["Progress ledger<br/>5 questions as JSON<br/>up to 10 parse attempts"] --> S{"Request satisfied?"}
        S -->|"no"| ST{"Looping or<br/>no progress?"}
        ST -->|"yes, stalls + 1"| TH{"Stall count<br/>above 2?"}
        TH -->|"no"| I["Append instruction<br/>to thread, rounds + 1"]
        ST -->|"no"| I
        I --> W{"next_speaker"}
        W --> FS["FileSurfer<br/>list_files, read_file"]
        W --> CO["Coder<br/>writes Python, no tools"]
        W --> CT["ComputerTerminal<br/>runs latest code block"]
        FS --> RD{"20 rounds used?"}
        CO --> RD
        CT --> RD
        RD -->|"no"| PL
    end
    L --> PL
    TH -->|"yes, reset stalls"| RP{"More than<br/>3 re-plans?"}
    RP -->|"no"| U
    RP -->|"yes"| FA
    S -->|"yes"| FA["Final answer<br/>FINAL_ANSWER_PROMPT"]
    RD -->|"yes"| FA
```

Not drawn: if the progress ledger fails to parse after `MAX_JSON_RETRIES` attempts, the loop also ends and goes to the final answer.

## How a run works

All steps are in [`run`](pattern.py#L260) unless noted.

1. **Facts pre-survey.** A planning Orchestrator conversation (`orchestrator("plan-0")`) answers [`FACTS_PROMPT`](pattern.py#L52): the four headings GIVEN OR VERIFIED FACTS, FACTS TO LOOK UP, FACTS TO DERIVE, EDUCATED GUESSES.
2. **Plan.** In the same conversation it answers [`PLAN_PROMPT`](pattern.py#L74), which lists the team as `name: description` lines ([`TEAM`](pattern.py#L30)) and asks for "a short bullet-point plan".
3. **Broadcast the task ledger.** [`TASK_LEDGER`](pattern.py#L80) (task, team, facts, plan) becomes the first and only message of the shared conversation `thread`.
4. **Progress ledger.** Each pass of the loop sends a fresh Orchestrator conversation the rendered thread plus [`PROGRESS_PROMPT`](pattern.py#L99), constrained to the [`PROGRESS_LEDGER`](pattern.py#L168) JSON schema. It retries up to `MAX_JSON_RETRIES` (10) times until [`_ledger_ok`](pattern.py#L254) accepts it; if none passes, the loop ends.
5. **Done?** If `is_request_satisfied.answer` is `true`, the loop ends.
6. **Stall check.** If `is_in_loop` is true or `is_progress_being_made` is not true, `stalls` goes up by 1. The counter is never decremented on a good step; it is reset only on a re-plan.
7. **Re-plan (outer loop again).** When `stalls > MAX_STALLS` (2), `stalls` returns to 0 and `replans` goes up by 1. If `replans > MAX_REPLANS` (3), the loop ends. Otherwise a new Orchestrator conversation reads the thread and answers [`FACTS_UPDATE_PROMPT`](pattern.py#L140), then [`PLAN_UPDATE_PROMPT`](pattern.py#L150) (root cause, then a new plan). The thread is **replaced** by one new task-ledger message, which resets every specialist, and the loop continues with no specialist turn this pass.
8. **Below the threshold, act.** The ledger's `instruction_or_question` is appended to the thread as an Orchestrator message, `rounds` goes up by 1, and the chosen specialist replies:
   - [`_file_surfer`](pattern.py#L190): an LLM agent with only `list_files` and `read_file`. Its turn ends after its first tool-calling response, and the tool output is its reply (its text, if it calls no tool). Output is truncated at the harness tool-output limit.
   - [`_coder`](pattern.py#L217): an LLM agent with no tools that writes a Python code block into its reply.
   - [`_terminal`](pattern.py#L224): no model call. It scans back through the thread, skipping its own messages, for the latest fenced code block (giving up after `TERMINAL_LOOKBACK` messages without one) and runs it with `workspace.run_python`. Non-Python blocks get a one-line refusal.
   The reply is appended to the thread under the speaker's name.
9. **Round cap.** The loop stops once `rounds` reaches `MAX_ROUNDS` (20 specialist turns).
10. **Final answer.** On every exit path, a final Orchestrator conversation reads the thread and answers [`FINAL_ANSWER_PROMPT`](pattern.py#L154) plus [`FINAL_FORMAT`](pattern.py#L165), the benchmark adapter sentence. Its text is the run's answer.

## A run in sequence

One plausible run: a stall builds up while the Coder's script keeps failing, the Orchestrator re-plans, and the second plan succeeds.

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant T as Shared thread
    participant FS as FileSurfer
    participant C as Coder
    participant CT as ComputerTerminal

    O->>O: Facts pre-survey, then plan
    O->>T: Broadcast task ledger
    loop Inner loop, one progress ledger per step
        O->>O: Progress ledger over the thread
        O->>T: Instruction to FileSurfer
        FS->>T: Output of read_file
        O->>O: Progress ledger, progress true
        O->>T: Instruction to Coder
        C->>T: Python code block
        O->>T: Instruction to ComputerTerminal
        CT->>T: Exit code 1 and a traceback
        O->>O: Progress ledger, progress false, stalls 1
        O->>T: Instruction to Coder
        C->>T: Revised code block
        O->>T: Instruction to ComputerTerminal
        CT->>T: Same error again
        O->>O: Progress ledger, in loop, stalls 2
        O->>T: Instruction to Coder
        C->>T: Third code block
    end
    alt Stall count above 2 on the next ledger
        O->>O: Update fact sheet, explain root cause, new plan
        O->>T: Clear thread and broadcast new task ledger
    else Stall count 2 or less
        O->>T: Instruction to the chosen specialist
    end
    loop Inner loop again, on the new plan
        O->>T: Instruction to Coder
        C->>T: New approach as code
        O->>T: Instruction to ComputerTerminal
        CT->>T: Exit code 0 and the result
        O->>O: Progress ledger, request satisfied true
    end
    O->>O: Review thread and write final answer
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Orchestrator | The task, the team descriptions and the whole shared thread (in each ledger, re-plan and final-answer call) | Write the fact sheet, plan and progress ledger; choose the next speaker and its instruction; write the final answer. No tools. | Touch the workspace in any way |
| FileSurfer | The whole thread, rendered as text, framed by [`SPEAK`](pattern.py#L49) | `list_files`, `read_file`; one tool-calling response per turn, whose output is its reply | Write files, run code, keep memory between turns |
| Coder | The whole thread, framed by `SPEAK` | Write text and one Python code block per reply. No tools. | Run code, read files directly, keep memory between turns |
| ComputerTerminal | The thread, scanned backwards for the latest code block | Run that block with `run_python` and report exit code and output. No LLM. | Reason, choose what to run, run non-Python blocks |

No agent has `write_file`. Files can only be created by Coder-written code that the ComputerTerminal runs, as in the original, where no Magentic-One agent has a write tool ([SOURCE.md](SOURCE.md), section 4).

## The two ledgers

**Task ledger** ([`TASK_LEDGER`](pattern.py#L80)): the first message of the thread, rebuilt on every re-plan.

| Field | Filled from |
|---|---|
| `task` | The user request |
| `team` | `TEAM`: one `name: description` line per specialist |
| `facts` | Answer to `FACTS_PROMPT` (then `FACTS_UPDATE_PROMPT` on a re-plan), under four headings: 1. GIVEN OR VERIFIED FACTS, 2. FACTS TO LOOK UP, 3. FACTS TO DERIVE, 4. EDUCATED GUESSES |
| `plan` | Answer to `PLAN_PROMPT` (then `PLAN_UPDATE_PROMPT` on a re-plan): a bullet-point plan |

**Progress ledger** ([`PROGRESS_PROMPT`](pattern.py#L99), schema [`PROGRESS_LEDGER`](pattern.py#L168)): answered before every step. Each key holds `{"reason": string, "answer": ...}`.

| JSON key | Question (verbatim) | `answer` type | Used for |
|---|---|---|---|
| `is_request_satisfied` | Is the request fully satisfied? | boolean | `true` ends the loop |
| `is_in_loop` | Are we in a loop where we are repeating the same requests and / or getting the same responses as before? | boolean | `true` adds a stall |
| `is_progress_being_made` | Are we making forward progress? | boolean | not `true` adds a stall |
| `next_speaker` | Who should speak next? | one of FileSurfer, Coder, ComputerTerminal | Chooses the specialist |
| `instruction_or_question` | What instruction or question would you give this team member? | string | Appended to the thread as the Orchestrator's message |

<details>
<summary>Verbatim prompts (from Microsoft's open-source implementation)</summary>

The full text of every prompt is in [`pattern.py`](pattern.py). The five progress-ledger questions, as sent:

```text
    - Is the request fully satisfied? (True if complete, or False if the original request has yet to be SUCCESSFULLY and FULLY addressed)
    - Are we in a loop where we are repeating the same requests and / or getting the same responses as before? Loops can span multiple turns, and can include repeated actions like scrolling up or down more than a handful of times.
    - Are we making forward progress? (True if just starting, or recent messages are adding value. False if recent messages show evidence of being stuck in a loop or if there is evidence of significant barriers to success such as the inability to read from a required file)
    - Who should speak next? (select from: {names})
    - What instruction or question would you give this team member? (Phrase as if speaking directly to them, and include any specific information they may need)
```

The re-plan step, `PLAN_UPDATE_PROMPT`:

```text
Please briefly explain what went wrong on this last run (the root cause of the failure), and then come up with a new plan that takes steps and/or includes hints to overcome prior challenges and especially avoids repeating the same mistakes. As before, the new plan should be concise, be expressed in bullet-point form, and consider the following team composition (do not involve any other outside people since we cannot contact anyone else):

{team}
```

`FACTS_UPDATE_PROMPT` asks the Orchestrator to rewrite the old fact sheet with anything new it has learned, and to "at least add or update one educated guess or hunch, and explain your reasoning."

</details>

## What makes it different

- **Versus the single agent ([`single_agent`](../single_agent/pattern.py)).** The baseline is one agent in one tool loop that plans, reads, codes and runs code itself. Here those jobs are split: the agent that decides never acts, the agent that writes code cannot run it, and the agent that runs code cannot think. Every step costs an extra Orchestrator call, and the explicit loop and progress checks replace the single agent's implicit judgement of when it is stuck.
- **Versus [`orchestrator_workers`](../orchestrator_workers/README.md).** Both have a lead that plans and directs. The Anthropic lead spawns subagents in parallel with structured briefs and synthesises their reports. The Magentic-One Orchestrator runs one specialist at a time over a single shared conversation and re-decides who speaks after every turn.
- **Versus [`swarm_handoff`](../swarm_handoff/README.md).** Both share one conversation among all agents. In Swarm the active agent hands control to the next one and there is no supervisor; here the Orchestrator chooses every speaker.
- **Versus [`planner_worker_judge`](../planner_worker_judge/README.md).** Both restart agents with fresh context. Cursor's judge starts each new cycle with only the codebase carried over; Magentic-One's restart is triggered by the stall counter and carries over an updated fact sheet and a new plan.
- **Versus [`planner_generator_evaluator`](../planner_generator_evaluator/README.md).** That harness gates progress on a sceptical evaluator scoring against thresholds. Here the Orchestrator judges its own team's progress through the ledger questions, and there is no separate verifier agent.

## When it should help, and when it should not

What the source reports ([paper](https://arxiv.org/abs/2411.04468)):

- Results: "We observed task-completion rates of 38% on GAIA [29] and 32.8% on WebArena [79]; and attained an accuracy of 27.7% on AssistantBench [71]." "Magentic-One (GPT-4o, o1-preview) achieves statistically comparable performance to SOTA methods on both GAIA and AssistantBench." The same table gives "Human 92.00±3.1" on GAIA.
- Ablations: "without the full ledgers, performance drops by 31%. Likewise, we find that all four worker agents are important: removing any single agent reduces performance by between 21% (Coder, Executor) to 39% (FileSurfer)."
- Task difficulty: "Magentic-One appears to compete better on hard tasks (e.g., level 3, hard) vs. easy tasks (e.g. level 1, easy)." The authors "hypothesize that Magentic-One introduces some fixed overhead or complexity that disproportionately helps with long multi-step tasks, while introducing more opportunities for errors on short few-step tasks."
- Limits: "the o1 model refused to complete 26% of WebArena Gitlab tasks, and 12% of Shopping Administration tasks". The blog ([B](https://www.microsoft.com/en-us/research/articles/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/), seen only through a summarising tool) describes the system as "far from human-level performance and can make mistakes", reports that "a misconfiguration led agents to repeatedly attempt and fail to log into a WebArena website", and advises keeping "humans in the loop for monitoring".

*Analysis (ours, not from the source):* by the authors' own hypothesis, the fixed per-step overhead (a progress-ledger call before every specialist turn) should pay off on long tasks where the team can get stuck, and cost accuracy and tokens on short ones. The published results come from web-heavy benchmarks with a WebSurfer; this implementation has no WebSurfer and a much simpler FileSurfer, the agent whose removal cost the most in the ablation. So the published numbers are not a prediction for this benchmark.

## How faithful this implementation is

The control flow, ledgers and stall rule follow the paper and Microsoft's open-source code. All Orchestrator prompts and the FileSurfer system prompt are verbatim, and the Coder system prompt is Microsoft's with its web and shell parts removed. The code used is `autogen-magentic-one` at tag `v0.4.0.dev3`, whose prompts are word for word the same in the later AgentChat port. The main deviations, with full reasons in [SOURCE.md](SOURCE.md) section 4:

- **No WebSurfer**, because the harness has no web access. Web examples are dropped from the Coder prompt; the facts prompt keeps "FACTS TO LOOK UP" verbatim.
- **Python only.** The original terminal also runs shell scripts; the harness has only `run_python`.
- **FileSurfer simplified** from a markdown file previewer with paging and find to `list_files` and `read_file`, keeping one action per turn.
- **Harness limits.** The thread is rendered as labelled text in one user message; each specialist turn is a fresh agent; the Orchestrator has a one-line system prompt instead of the original empty one; no wall-clock limit (the token budget caps the run instead).
- **One model for every agent.** The paper used GPT-4o for all agents, and one configuration used o1-preview for the outer loop and the Coder.
- **Not scaled down.** Stall threshold, re-plans and rounds use the source values.
- **Benchmark adapter.** A final answer is always produced (the paper says the Orchestrator reports "either a final answer, or its best educated guess"), with one added sentence asking for the task's required format. The paper notes "each benchmark used a unique final prompt", but the GAIA prompt itself was not published.
- **Omitted:** the original Coder's `TERMINATE` halt and the optional human-in-the-loop agent.

Not verified ([SOURCE.md](SOURCE.md) section 6): whether `v0.4.0.dev3` is exactly the code used in the paper's experiments, and whether the stall counter decremented on progress in those experiments (the paper is silent; one code version does, the other does not).

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `MAX_STALLS` | 2 (re-plan when the counter exceeds it) | Source: paper, "≤ 2 in our experiments" (the code default is 3) |
| Stall counter on a good step | unchanged; reset to 0 on re-plan | Source: [C1] code (paper silent) |
| `MAX_REPLANS` | 3 | Source: [C1] default `max_replans=3` |
| `MAX_ROUNDS` | 20 specialist turns | Source: [C1] default `max_rounds=20` |
| `MAX_JSON_RETRIES` | 10 | Source: [C1] `max_json_retries = 10` |
| `TERMINAL_LOOKBACK` | 5 messages | Source: [C1] `check_last_n_message=5` |
| `NAMES` order | FileSurfer, Coder, ComputerTerminal | Source: [C2] order with WebSurfer removed |
| `ORCHESTRATOR_SYSTEM` | "You are the Orchestrator." | Our choice (source uses an empty system message) |
| `SPEAK` | Frame for a specialist turn | Our choice |
| `FINAL_FORMAT` | "Give the final answer in exactly the format the original request asks for." | Our choice (benchmark adapter) |
| Max time | none | Our choice (harness token budget instead) |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): dead_end 1.00; many_bugs 1.00, 25.1× the single agent's tokens.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): code_impl 1.00; crafting 1.00, 8.3× the single agent's tokens.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.00; crafting 1.00; multi_doc 0.80; scheduling 0.86, 10.0× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns dual_ledger --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns dual_ledger --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Fourney et al., arXiv 2411.04468](https://arxiv.org/abs/2411.04468) ([PDF](https://arxiv.org/pdf/2411.04468)): section 4 for the Orchestrator's two loops and the team; the results tables, ablations and error analysis for evidence and limits. The appendix holds no prompts.
- [Microsoft's open-source implementation](https://aka.ms/magentic-one) (github.com/microsoft/autogen, `autogen-magentic-one` at tag `v0.4.0.dev3`): `agents/orchestrator_prompts.py` and `agents/orchestrator.py` for the exact prompts and loop logic.
- The AgentChat port in the same repository (`autogen_agentchat/teams/_group_chat/_magentic_one/`): the later version, with identical prompts and a stall counter that decrements on progress.
- [Microsoft Research blog post](https://www.microsoft.com/en-us/research/articles/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/): a short overview and the authors' safety notes.
- [SOURCE.md](SOURCE.md): every mechanism matched to a source quote, every parameter and every deviation.
