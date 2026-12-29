"""Magentic-One: an Orchestrator with a Task Ledger (outer loop) and a Progress Ledger (inner loop) directs FileSurfer, Coder and ComputerTerminal.

    outer loop: [Orchestrator] facts pre-survey -> plan -> task ledger broadcast (all agents reset)
    inner loop: [Orchestrator] progress ledger {satisfied? looping? progressing? next speaker, instruction}
                -> FileSurfer (read-only file browsing) | Coder (writes code, runs nothing) | ComputerTerminal (runs the code)
                stall counter > 2 -> update facts, explain root cause, new plan, reset everyone, back to the outer loop
    end:        [Orchestrator] reviews the transcript and gives the final answer

All agents share one broadcast conversation, cleared on every re-plan. The WebSurfer is omitted (no web).
Sources: Fourney et al., "Magentic-One: A Generalist Multi-Agent System for Solving Complex Tasks"
(arXiv 2411.04468, section 4); orchestrator, Coder, FileSurfer and Executor prompts from Microsoft's
open-source implementation (github.com/microsoft/autogen, autogen-magentic-one at tag v0.4.0.dev3, and
autogen-agentchat _magentic_one/_prompts.py). See SOURCE.md.
"""
CATEGORY = "swarm"
import re
import threading

from swarmbench import BOOL, STR, Tool, enum, obj
from swarmbench.core import BudgetExceeded
from swarmbench.llm import ModelCallFailed

# ---- team (names and descriptions from the open-source implementation) -----------------------------
FILE_SURFER, CODER, TERMINAL = "FileSurfer", "Coder", "ComputerTerminal"
DESCRIPTIONS = {
    FILE_SURFER: "An agent that can handle local files.",
    CODER: "A helpful and general-purpose AI assistant that has strong language skills, and Python skills.",
    TERMINAL: "A computer terminal that performs no other action than running Python scripts (provided to it quoted in ```python code blocks).",
}
NAMES = list(DESCRIPTIONS)
TEAM = "\n".join(f"{n}: {d}" for n, d in DESCRIPTIONS.items())

FILE_SURFER_SYSTEM = (
    "You are a helpful AI Assistant.\n"
    "When given a user query, use available functions to help the user with their request."
)
CODER_SYSTEM = """You are a helpful AI assistant.
Solve tasks using your coding and language skills.
In the following cases, suggest python code (in a python coding block) for the user to execute.
    1. When you need to collect info, use the code to output the info you need, for example, read a file, print the content of a file, get the current date/time, check the operating system. After sufficient info is printed and the task is ready to be solved based on your language skill, you can solve the task by yourself.
    2. When you need to perform some task with code, use the code to perform the task and output the result. Finish the task smartly.
Solve the task step by step if you need to. If a plan is not provided, explain your plan first. Be clear which step uses code, and which step uses your language skill.
When using code, you must indicate the script type in the code block. The user cannot provide any other feedback or perform any other action beyond executing the code you suggest. The user can't modify your code. So do not suggest incomplete code which requires users to modify. Don't use a code block if it's not intended to be executed by the user.
Don't include multiple code blocks in one response. Do not ask users to copy and paste the result. Instead, use the 'print' function for the output when relevant. Check the execution result returned by the user.
If the result indicates there is an error, fix the error and output the code again. Suggest the full code instead of partial code or code changes. If the error can't be fixed or if the task is not solved even after the code is executed successfully, analyze the problem, revisit your assumption, collect additional info you need, and think of a different approach to try.
When you find an answer, verify the answer carefully. Include verifiable evidence in your response if possible."""
# The source's orchestrator system message is the empty string; a non-empty one naming the role is used
# because the harness always sends a system prompt (see SOURCE.md, deviations).
ORCHESTRATOR_SYSTEM = "You are the Orchestrator."
SPEAK = "Below is the team conversation so far. You are {name}. Respond to the Orchestrator's latest message.\n\n{thread}"

# ---- orchestrator prompts (verbatim from the open-source implementation) ---------------------------
FACTS_PROMPT = """Below I will present you a request. Before we begin addressing the request, please answer the following pre-survey to the best of your ability. Keep in mind that you are Ken Jennings-level with trivia, and Mensa-level with puzzles, so there should be a deep well to draw from.

Here is the request:

{task}

Here is the pre-survey:

    1. Please list any specific facts or figures that are GIVEN in the request itself. It is possible that there are none.
    2. Please list any facts that may need to be looked up, and WHERE SPECIFICALLY they might be found. In some cases, authoritative sources are mentioned in the request itself.
    3. Please list any facts that may need to be derived (e.g., via logical deduction, simulation, or computation)
    4. Please list any facts that are recalled from memory, hunches, well-reasoned guesses, etc.

When answering this survey, keep in mind that "facts" will typically be specific names, dates, statistics, etc. Your answer should use headings:

    1. GIVEN OR VERIFIED FACTS
    2. FACTS TO LOOK UP
    3. FACTS TO DERIVE
    4. EDUCATED GUESSES

DO NOT include any other headings or sections in your response. DO NOT list next steps or plans until asked to do so."""

PLAN_PROMPT = """Fantastic. To address this request we have assembled the following team:

{team}

Based on the team composition, and known and unknown facts, please devise a short bullet-point plan for addressing the original request. Remember, there is no requirement to involve all team members -- a team member's particular expertise may not be needed for this task."""

TASK_LEDGER = """We are working to address the following user request:

{task}


To answer this request we have assembled the following team:

{team}


Here is an initial fact sheet to consider:

{facts}


Here is the plan to follow as best as possible:

{plan}"""

PROGRESS_PROMPT = """Recall we are working on the following request:

{task}

And we have assembled the following team:

{team}

To make progress on the request, please answer the following questions, including necessary reasoning:

    - Is the request fully satisfied? (True if complete, or False if the original request has yet to be SUCCESSFULLY and FULLY addressed)
    - Are we in a loop where we are repeating the same requests and / or getting the same responses as before? Loops can span multiple turns, and can include repeated actions like scrolling up or down more than a handful of times.
    - Are we making forward progress? (True if just starting, or recent messages are adding value. False if recent messages show evidence of being stuck in a loop or if there is evidence of significant barriers to success such as the inability to read from a required file)
    - Who should speak next? (select from: {names})
    - What instruction or question would you give this team member? (Phrase as if speaking directly to them, and include any specific information they may need)

Please output an answer in pure JSON format according to the following schema. The JSON object must be parsable as-is. DO NOT OUTPUT ANYTHING OTHER THAN JSON, AND DO NOT DEVIATE FROM THIS SCHEMA:

    {{
       "is_request_satisfied": {{
            "reason": string,
            "answer": boolean
        }},
        "is_in_loop": {{
            "reason": string,
            "answer": boolean
        }},
        "is_progress_being_made": {{
            "reason": string,
            "answer": boolean
        }},
        "next_speaker": {{
            "reason": string,
            "answer": string (select from: {names})
        }},
        "instruction_or_question": {{
            "reason": string,
            "answer": string
        }}
    }}"""

FACTS_UPDATE_PROMPT = """As a reminder, we are working to solve the following task:

{task}

It's clear we aren't making as much progress as we would like, but we may have learned something new. Please rewrite the following fact sheet, updating it to include anything new we have learned that may be helpful. Example edits can include (but are not limited to) adding new guesses, moving educated guesses to verified facts if appropriate, etc. Updates may be made to any section of the fact sheet, and more than one section of the fact sheet can be edited. This is an especially good time to update educated guesses, so please at least add or update one educated guess or hunch, and explain your reasoning.

Here is the old fact sheet:

{facts}"""

PLAN_UPDATE_PROMPT = """Please briefly explain what went wrong on this last run (the root cause of the failure), and then come up with a new plan that takes steps and/or includes hints to overcome prior challenges and especially avoids repeating the same mistakes. As before, the new plan should be concise, be expressed in bullet-point form, and consider the following team composition (do not involve any other outside people since we cannot contact anyone else):

{team}"""

FINAL_ANSWER_PROMPT = """We are working on the following task:
{task}

We have completed the task.

The above messages contain the conversation that took place to complete the task.

Based on the information gathered, provide the final answer to the original request.
The answer should be phrased as if you were speaking to the user."""
# The paper: "each benchmark used a unique final prompt to ensure answers were expressed in the
# benchmark-specific prescribed format". This benchmark's version of that addition:
FINAL_FORMAT = "\nGive the final answer in exactly the format the original request asks for."

_ANS_BOOL, _ANS_STR = obj(reason=STR, answer=BOOL), obj(reason=STR, answer=STR)
PROGRESS_LEDGER = obj(
    is_request_satisfied=_ANS_BOOL,
    is_in_loop=_ANS_BOOL,
    is_progress_being_made=_ANS_BOOL,
    next_speaker=obj(reason=STR, answer=enum(*NAMES)),
    instruction_or_question=_ANS_STR,
)

# ---- limits -------------------------------------------------------------------------------------------
MAX_STALLS = 2          # paper: re-plan when the counter exceeds the threshold ("<= 2 in our experiments")
MAX_REPLANS = 3         # implementation default (max_replans=3)
MAX_ROUNDS = 20         # implementation default (max_rounds=20): agent turns per run
MAX_JSON_RETRIES = 10   # implementation: retries when the progress ledger does not parse
TERMINAL_LOOKBACK = 5   # implementation: Executor checks the last 5 messages for a code block
NO_CODE = "No code block detected in the messages. Please provide a markdown-encoded code block to execute for the original task."
CODE_BLOCK = re.compile(r"```(\w+)\n(.*?)\n```", re.DOTALL)


def _render(thread):
    return "\n\n".join(f"[{src}]\n{text}" for src, text in thread)


def _file_surfer(ctx, thread, n):
    """LLM agent with read-only file tools. As in the implementation, one action per request: the result
    of its tool call (the 'page' it opened) is its reply."""
    holder, seen, lock = {}, [], threading.Lock()  # a turn's tool calls run in parallel threads

    def wrap(tool):
        def fn(args):
            try:
                out = tool.fn(args)
            except (BudgetExceeded, ModelCallFailed):
                raise
            except Exception as e:
                out = f"Error: {type(e).__name__}: {e}"
            with lock:
                seen.append(f"{tool.name}({args}):\n{out}")
            holder["agent"].end_turn()
            return out
        return Tool(tool.name, tool.description, tool.input_schema, fn)

    tools = [wrap(t) for t in ctx.tools() if t.name in ("list_files", "read_file")]
    holder["agent"] = agent = ctx.agent(f"{FILE_SURFER}-{n}", FILE_SURFER_SYSTEM, tools=tools, tier="worker")
    text = agent.run(SPEAK.format(name=FILE_SURFER, thread=_render(thread)))
    reply = "\n\n".join(seen) if seen else text
    limit = ctx.config.tool_output_limit
    return reply if len(reply) <= limit else reply[:limit] + f"\n[truncated {len(reply) - limit} chars]"


def _coder(ctx, thread, n):
    """LLM agent with no tools: writes code into its reply for the ComputerTerminal to run."""
    return ctx.agent(f"{CODER}-{n}", CODER_SYSTEM, tools=[], tier="worker").run(
        SPEAK.format(name=CODER, thread=_render(thread))
    )


def _terminal(ctx, thread):
    """Deterministic, no LLM: runs the most recent code block in the conversation (Executor in the source)."""
    checked = 0
    for src, text in reversed(thread):
        if src == TERMINAL:
            continue
        m = CODE_BLOCK.search(text)
        if m:
            lang, code = m.group(1).lower(), m.group(2)
            if lang not in ("python", "py"):
                return f"Only Python code blocks can be run here; the latest code block is marked '{lang}'."
            out = ctx.workspace.run_python(code)
            ctx.log("tool", agent=TERMINAL, tool="run_python", error=False, output=out[:1000])
            hit = re.match(r"exit code (-?\d+)\n--- stdout ---\n(.*)\n--- stderr ---\n(.*)\Z", out, re.DOTALL)
            if not hit:  # timeout
                return out
            rc, output = hit.group(1), (hit.group(2) + hit.group(3)).strip()
            if not output:
                return (f"The script ran but produced no output to console. The Unix exit code was: {rc}. "
                        "If you were expecting output, consider revising the script to ensure content is printed to stdout.")
            limit = ctx.config.tool_output_limit
            if len(output) > limit:
                output = output[:limit] + f"\n[truncated {len(output) - limit} chars]"
            return f"The script ran, then exited with Unix exit code: {rc}\nIts output was:\n{output}"
        checked += 1
        if checked >= TERMINAL_LOOKBACK:
            break
    return NO_CODE


def _ledger_ok(p):
    return all(isinstance(p.get(k), dict) and "answer" in p[k] for k in PROGRESS_LEDGER["properties"]) and (
        p["is_request_satisfied"]["answer"] is True or p["next_speaker"]["answer"] in NAMES
    )


def run(task, ctx):
    def orchestrator(tag):
        return ctx.agent(f"orchestrator-{tag}", ORCHESTRATOR_SYSTEM, tools=[])

    # Outer loop, first pass: facts pre-survey, then plan, in one planning conversation.
    planner = orchestrator("plan-0")
    facts = planner.send(FACTS_PROMPT.format(task=task))
    plan = planner.send(PLAN_PROMPT.format(team=TEAM))
    thread = [("Orchestrator", TASK_LEDGER.format(task=task, team=TEAM, facts=facts, plan=plan))]

    stalls, replans, rounds = 0, 0, 0
    for step in range(MAX_ROUNDS + MAX_REPLANS + 2):  # every pass is an agent turn or a re-plan
        if rounds >= MAX_ROUNDS:
            break
        # Inner loop: progress ledger over the shared conversation.
        prompt = _render(thread) + "\n\n" + PROGRESS_PROMPT.format(task=task, team=TEAM, names=", ".join(NAMES))
        p = {}
        for _ in range(MAX_JSON_RETRIES):
            p = orchestrator(f"ledger-{step}").ask_json(prompt, PROGRESS_LEDGER)
            if _ledger_ok(p):
                break
        if not _ledger_ok(p):
            break
        if p["is_request_satisfied"]["answer"] is True:
            break

        if p["is_in_loop"]["answer"] is True or p["is_progress_being_made"]["answer"] is not True:
            stalls += 1
            if stalls > MAX_STALLS:
                stalls, replans = 0, replans + 1
                if replans > MAX_REPLANS:
                    break
                # Reflect and update the task ledger, then reset every agent and re-broadcast it.
                updater = orchestrator(f"plan-{replans}")
                facts = updater.send(_render(thread) + "\n\n" + FACTS_UPDATE_PROMPT.format(task=task, facts=facts))
                plan = updater.send(PLAN_UPDATE_PROMPT.format(team=TEAM))
                thread = [("Orchestrator", TASK_LEDGER.format(task=task, team=TEAM, facts=facts, plan=plan))]
                continue

        speaker = p["next_speaker"]["answer"]
        thread.append(("Orchestrator", p["instruction_or_question"]["answer"]))
        rounds += 1
        if speaker == FILE_SURFER:
            reply = _file_surfer(ctx, thread, rounds)
        elif speaker == CODER:
            reply = _coder(ctx, thread, rounds)
        else:
            reply = _terminal(ctx, thread)
        thread.append((speaker, reply or "(no reply)"))

    # Upon termination of both loops: the Orchestrator reviews the transcript and gives the final answer.
    return orchestrator("final").send(_render(thread) + "\n\n" + FINAL_ANSWER_PROMPT.format(task=task) + FINAL_FORMAT)
