# dual_ledger (Magentic-One): sources and fidelity notes

Sources, and how each was loaded:
- [P] Fourney, Bansal, Mozannar, Tan, Salinas, Zhu, Niedtner, Proebsting, Bassman, Gerrits, Alber, Chang, Loynd, West, Dibia, Awadallah, Kamar, Hosn, Amershi (Microsoft Research AI Frontiers), "Magentic-One: A Generalist Multi-Agent System for Solving Complex Tasks", arXiv 2411.04468v1, 7 Nov 2024. The PDF (https://arxiv.org/pdf/2411.04468) was downloaded and its text extracted with pypdf, so quotes from [P] are exact. The HTML version was also queried through a summarising fetch tool. **The paper's appendix holds no prompts.** It has only A (statistics), B (capability mapping) and C (error-analysis code book).
- [C1] Microsoft's open-source implementation that the paper links (https://aka.ms/magentic-one, "We implement Magentic-One on the multi-agent platform AutoGen version 0.4" [P]). The package `autogen-magentic-one` at git tag `v0.4.0.dev3` of github.com/microsoft/autogen was downloaded raw with curl: `agents/orchestrator_prompts.py`, `agents/orchestrator.py`, `agents/base_orchestrator.py`, `agents/coder.py` (Coder and Executor), `agents/file_surfer/file_surfer.py`, `examples/example.py`. These files are the source of the orchestrator prompts used here.
- [C2] The later AgentChat port on `main` of the same repository, downloaded raw with curl: `autogen_agentchat/teams/_group_chat/_magentic_one/_prompts.py` and `_magentic_one_orchestrator.py`, plus `autogen_ext/teams/magentic_one.py`, `autogen_ext/agents/magentic_one/_magentic_one_coder_agent.py` and `autogen_ext/agents/file_surfer/_file_surfer.py`. Its prompts are word-for-word the same as [C1]. It is used only where noted.
- [B] Microsoft Research blog, "Magentic-One: A generalist multi-agent system for solving complex tasks" (https://www.microsoft.com/en-us/research/articles/magentic-one-a-generalist-multi-agent-system-for-solving-complex-tasks/). This was read only through the summarising fetch tool, which returned short quoted fragments.

## 1. Summary

Magentic-One was built by Microsoft Research (AI Frontiers) on AutoGen. It is a team of five agents. An Orchestrator directs four specialists: WebSurfer (drives a Chromium browser), FileSurfer (a read-only markdown file previewer), Coder (an LLM that writes code) and ComputerTerminal (deterministically runs that code). The Orchestrator runs two nested loops. In the outer loop it builds a Task Ledger. This is a fact sheet with given or verified facts, facts to look up, facts to derive and educated guesses, plus a bullet-point plan. In the inner loop, before every step, it fills in a Progress Ledger that answers five questions: is the request satisfied, is the team looping, is it making progress, who speaks next, and with what instruction. All agents share one broadcast conversation. A stall counter goes up whenever the team loops or makes no progress. When it exceeds 2, the Orchestrator reflects, rewrites the fact sheet and the plan, resets every agent, and starts a new inner loop. When the loops end, it reviews the transcript and gives the final answer [P][C1].

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Orchestrator plus specialists; the Orchestrator does not act itself | "The team consists of five agents: a Coder, Computer Terminal, File Surfer, Web Surfer, and Orchestrator." "the Orchestrator knows what to do, but cannot directly act" [P] (said of WebSurfer) | The Orchestrator is a tool-less agent. Only the specialists touch the workspace. |
| Outer loop: Task Ledger facts first | "pre-populates the task ledger with vital information– given or verified facts, facts to look up (e.g., via web search), facts to derive (e.g., programmatically, or via reasoning), and educated guesses" [P] | `FACTS_PROMPT`, verbatim from [C1] `ORCHESTRATOR_CLOSED_BOOK_PROMPT` (four headings GIVEN OR VERIFIED FACTS / FACTS TO LOOK UP / FACTS TO DERIVE / EDUCATED GUESSES). |
| Plan made after the facts, from team descriptions | "Only after the facts and guesses in the task ledger have been populated, the Orchestrator considers the makeup of the team ... uses each team member's description, along with the current task ledger, to devise a step-by-step plan" [P] | `PLAN_PROMPT` (verbatim [C1]) is sent in the same planning conversation, right after the facts answer. `TEAM` is built as "name: description" lines, as in [C1]. |
| Plan is a hint, not a script | "it serves more as a hint for step-by-step execution – neither the Orchestrator nor the other agents are required to follow it exactly" [P] | The ledger text says "the plan to follow as best as possible" (verbatim [C1]). Nothing in the code enforces plan steps. |
| Task Ledger broadcast to all agents | [C1]: "Send everyone the plan" (code comment); `ORCHESTRATOR_SYNTHESIZE_PROMPT` | `TASK_LEDGER` (verbatim [C1]) becomes the first message of the shared conversation `thread`. |
| Shared broadcast conversation | In [C1] every agent is `@default_subscription` and receives each `BroadcastMessage`. The orchestrator broadcasts its instruction "to everyone else". | One `thread` list. Every specialist sees the whole thread when it speaks, and the Orchestrator reads it for every ledger. |
| Inner loop: Progress Ledger, five questions | "Is the request fully satisfied ... Is the team looping or repeating itself? ... Is forward progress being made? ... Which agent should speak next? ... What instruction or question should be asked of this team member?" [P] | `PROGRESS_PROMPT`, verbatim [C1] `ORCHESTRATOR_LEDGER_PROMPT`, with the JSON schema enforced as structured output (`PROGRESS_LEDGER`, reason and answer per question, next speaker restricted to team names). |
| Ledger considers task ledger plus conversation | "the Orchestrator considers both the task ledger (containing facts, guesses, and a plan), and the current agent conversation context" [P] | The prompt is the rendered thread (which starts with the task ledger) plus the progress prompt. |
| Completion check | [C1]: `if ledger_dict["is_request_satisfied"]["answer"] is True:` then the final answer | The loop ends and goes to the final answer. |
| Stall counter | "If a loop is detected, or there is a lack of forward progress, the counter is incremented." [P] | `stalls += 1` when `is_in_loop` is true or `is_progress_being_made` is false. There is no decrement on progress, as in [C1] (see section 4). |
| Threshold and re-plan | "As long as this counter remains below a threshold (≤ 2 in our experiments) ... if the counter exceeds the threshold, the Orchestrator breaks from the inner loop, and proceeds with another iteration of the outer loop." [P] | `if stalls > MAX_STALLS` (2). Below the threshold the step proceeds normally with the chosen speaker, as in [C1]. |
| Reflection and ledger update | "initiating a reflection and self-refinement step [48], where it identifies what may have gone wrong, what new information it learned along the way ... It then updates the task ledger, revises the original plan" [P] | A planning conversation over the thread: `FACTS_UPDATE_PROMPT`, then `PLAN_UPDATE_PROMPT` ("briefly explain what went wrong ... root cause ... new plan"), both verbatim from [C1]. The stall counter resets to 0 ([C1]). |
| Reset all agents after a plan update | "we force all agents to clear their contexts and reset their states after each plan update" [P]; [C1]: "Reset everyone, then rebroadcast the new plan" | `thread` is replaced by a single new task-ledger message. Specialists keep no state outside the thread (each turn builds a fresh harness agent from it), so clearing the thread resets them. |
| Termination logic | "until the Orchestrator determines the task is complete or the team has reached some (parameterized and configurable) termination logic, such as reaching a maximum number of attempts, or exceeding a specified maximum time limit" [P] | Stops on satisfied, on more than `MAX_REPLANS` re-plans, or after `MAX_ROUNDS` specialist turns (both [C1] defaults). |
| Final answer | "upon termination of both loops, the Orchestrator reviews the full transcript, along with the ledger, and reports either a final answer, or its best educated guess." [P] | The Orchestrator gets the thread (whose first message is the ledger) plus `FINAL_ANSWER_PROMPT` (verbatim [C1] `ORCHESTRATOR_GET_FINAL_ANSWER`). This runs on every termination path. |
| Benchmark-specific final prompt | "each benchmark used a unique final prompt to ensure answers were expressed in the benchmark-specific prescribed format" [P] | One added sentence: "Give the final answer in exactly the format the original request asks for." This is the benchmark adapter. |
| FileSurfer: read-only file browsing | "This file preview application is read-only ... The FileSurfer can also perform common navigation tasks such as listing the contents of directories" [P]. In [C1] it makes one LLM call with tools and returns the viewport. | An LLM agent with only `list_files` and `read_file`. As in [C1] it takes one action per request: its turn ends after its first tool call, and the tool output (the "page") is its reply. If it calls no tool, its text is the reply. System prompt verbatim from [C1]. |
| Coder writes code but does not run it | "specialized through its system prompt for writing code, analyzing information collected from the other agents, or creating new artifacts. The coder agent can both author new programs and debug its previous programs when presented with console output." [P] | A tool-less LLM agent. System prompt is the [C2] Coder system message (the [C1] text minus its "TERMINATE" and "# filename" lines), with the web and shell parts removed (section 4). |
| ComputerTerminal runs code deterministically, no LLM | "the ComputerTerminal deterministically runs Python code, or shell commands, when asked" "a console shell where the Coder's programs can be executed" [P] | `_terminal` makes no model call. Like [C1] `Executor`, it scans back through the thread (at most 5 messages without code) for the latest fenced code block and runs it with `workspace.run_python`. It replies with the [C1] Executor messages: exit code plus output, or the no-output and no-code-block messages. |
| Progress-ledger parse retries | [C1]: `max_json_retries = 10` | Up to 10 `ask_json` attempts. If none parses, the loop ends and the final answer is produced. |

## 3. Parameters

| parameter | value used | from source, or our choice |
|---|---|---|
| MAX_STALLS (stall threshold) | 2; re-plan when the counter exceeds 2 | [P] "≤ 2 in our experiments". ([C1]'s code default is 3. The paper's own number is used.) |
| Stall counter on progress | unchanged (no decrement); reset to 0 on re-plan | [C1]. [P] does not say. [C2] instead decrements by 1 on a non-stalled step. |
| MAX_REPLANS | 3 | [C1] default `max_replans=3`. |
| MAX_ROUNDS | 20 specialist turns | [C1] default `max_rounds=20`. ([C1]'s example script uses 30 with `max_time=25*60`. [P] mentions "a time budget (e.g., 25 mins)".) |
| Max time | none (the harness token budget caps the run instead) | Our choice. The harness has no wall-clock limit for patterns. |
| MAX_JSON_RETRIES | 10 | [C1]. |
| TERMINAL_LOOKBACK | 5 messages | [C1] `check_last_n_message=5`. |
| Team order in `next_speaker` enum | FileSurfer, Coder, ComputerTerminal | [C2] `magentic_one.py` order (FileSurfer, WebSurfer, Coder, ComputerTerminal) with WebSurfer removed. |
| Orchestrator system prompt | "You are the Orchestrator." | Our choice. [C1] uses an empty system message, but the harness always sends one. |
| Specialist turn prompt | "Below is the team conversation so far. You are {name}. Respond to the Orchestrator's latest message." followed by the thread | Our choice. In [C1] the agent's chat history is the broadcast messages, and it is asked to reply. The harness needs a single prompt, so the thread is rendered as text with a one-line frame. |

## 4. Deviations and omissions

- **WebSurfer omitted** (domain-specific: no web access in the harness). Its prompt-side traces are also removed: "browse or search the web" and "print the content of a webpage" are dropped from the Coder prompt's examples. The facts prompt is kept verbatim, including "FACTS TO LOOK UP" and "WHERE SPECIFICALLY they might be found". In this harness the only place to look things up is the workspace files.
- **Coder description trimmed.** The source describes the Coder as having "Linux command line skills" and its prompt's examples include downloading a file. Both are removed because the terminal here runs Python only and there is no web access; the rest of the Coder prompt is verbatim.
- **Shell scripts dropped.** In the source the ComputerTerminal runs Python or `sh` blocks, and can install libraries. The harness gives only `run_python`, so the Coder prompt asks only for Python blocks, the terminal description says Python only, and a non-Python block gets a one-line refusal (our wording).
- **FileSurfer's file previewer** (markdown conversion of PDFs, Office files, audio and so on, with paging, find-on-page and find-next) is mapped to `list_files` and `read_file`. One action per turn is kept. Paging is replaced by whole-file reads truncated at the harness's 20,000-character tool-output limit.
- **No direct file writing for any agent.** No Magentic-One agent has a write tool. Files are created by Coder-written code that the terminal runs. So `write_file` is not given to anyone.
- **Message roles.** In [C1] the orchestrator's own messages are assistant turns and others' are user turns. Here the thread is rendered as labelled text inside one user message, because the harness agent takes text prompts.
- **Fresh harness agent per specialist turn.** The Coder and FileSurfer keep no private memory between turns. In [C1] their history is also just the broadcast messages; the FileSurfer's own tool calls are not kept and only its returned page is. The FileSurfer's persistent browser position has no equivalent, because `read_file` is stateless.
- **Final-answer prompt says "We have completed the task."** even when the run ends on a limit. This matches [C2], which uses the same prompt on "Max rounds reached". [C1] produces a final answer only when the request is satisfied. [P] says a final answer "or its best educated guess" upon termination, so this pattern always produces one.
- **[C1] TERMINATE halt omitted.** In [C1] a Coder reply containing "TERMINATE" sets `request_halt` and stops the run. [P] does not describe it, and [C2] removed it from the Coder prompt.
- **Human user agent omitted.** [C1]'s example adds a `UserProxy`, and [C2] has an optional `hil_mode`. The benchmark is autonomous.
- **Model choice.** [P] used GPT-4o for all agents, and one configuration used o1-preview for the Orchestrator's outer loop and the Coder. The benchmark uses one model for all agents.
- **Not scaled:** stall threshold, replans and rounds use the source values.

## 5. Results and limits the source reports

From [P] (https://arxiv.org/abs/2411.04468):
- "We observed task-completion rates of 38% on GAIA [29] and 32.8% on WebArena [79]; and attained an accuracy of 27.7% on AssistantBench [71]."
- Table 1 (test sets): "Magentic-One (GPT-4o) 32.33±5.3 11.0 ±4.6 25.3 ±6.3 32.8±3.2" and "Magentic-One (GPT-4o, o1) 38.00±5.5 13.3 ±4.9 27.7 ±6.5 *" (columns: GAIA, AssistantBench (EM), AssistantBench (accuracy), WebArena). The same table gives "Human 92.00±3.1 – – 78.2±2.8".
- "Magentic-One (GPT-4o, o1-preview) achieves statistically comparable performance to SOTA methods on both GAIA and AssistantBench."
- "On the the validation set, Magentic-One correctly performed 35.1% of tasks (148 of 422), falling to 30.5% (119 of 390) for the test set." (WebArena)
- "We find that the Orchestrator's ledgers are important to Magentic-One's performance: without the full ledgers, performance drops by 31%. Likewise, we find that all four worker agents are important: removing any single agent reduces performance by between 21% (Coder, Executor) to 39% (FileSurfer)."
- "Magentic-One appears to compete better on hard tasks (e.g., level 3, hard) vs. easy tasks (e.g. level 1, easy)." "We hypothesize that Magentic-One introduces some fixed overhead or complexity that disproportionately helps with long multi-step tasks, while introducing more opportunities for errors on short few-step tasks."
- "the o1 model refused to complete 26% of WebArena Gitlab tasks, and 12% of Shopping Administration tasks"

From [B] (summary tool, fragments only): "far from human-level performance and can make mistakes"; "a misconfiguration led agents to repeatedly attempt and fail to log into a WebArena website"; "Users are advised to keep humans in the loop for monitoring".

## 6. What could not be verified

- Whether tag `v0.4.0.dev3` is exactly the code version used for the paper's experiments. [P] says only "AutoGen version 0.4" and that experiments ran "between August and October 2024". The prompts are identical in dev3, dev6, dev8, dev10 and the later [C2] port.
- Whether the stall counter in the experiments decremented on progress. [P] is silent, [C1] does not decrement, and [C2] does.
- The paper's exact GAIA-specific final-answer prompt. It is mentioned but not published in [P].
- The blog [B] was seen only through a summarising tool. Its quotes are fragments and were not checked against the raw page.

## Published-benchmark runs (2026-12-16)

The benchmark runs in [docs/RESULTS.md](../../docs/RESULTS.md) add the WebSurfer back, with Magentic-One's WebSurfer description. It browses with WebSearch and WebFetch, because this harness has no Chromium browser, so clicking, scrolling, form filling and screenshots aren't available. The Orchestrator prompts, ledgers, stall counter and re-planning are imported unchanged from `pattern.py`. See `benchmarks/assistantbench/ab_run.py`.
