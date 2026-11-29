"""Anthropic's multi-agent Research system: a lead agent plans, runs subagents in parallel, and synthesises.

    task -> [lead + tools + memory + run_subagent]
              plan -> save plan to memory (.swarm/memory.md)
              -> run_subagent x N in one turn (parallel, synchronous: the lead waits for the whole set)
                   [subagent] own context, gets only the brief, returns a condensed report
              -> synthesise -> more research needed? create more subagents / refine strategy : exit loop
         -> lead writes the final answer itself

The lead's prompt carries the source's effort-scaling rules and the required contents of a subagent brief
(objective, output format, tools and sources, boundaries). The separate CitationAgent step is left out (see
SOURCE.md). Benchmark adapter: the lead's final message is the answer in the task's format, instead of a
Markdown research report.

Sources: Anthropic, "How we built our multi-agent research system" (anthropic.com/engineering/
multi-agent-research-system, Jun 2025), its published example prompts (anthropic-cookbook
patterns/agents/prompts), and "Building effective agents" (orchestrator-workers workflow).
"""
CATEGORY = "swarm"
import itertools
import threading

from swarmbench import STR, Tool, obj

MAX_SUBAGENTS = 20  # cookbook lead prompt: "Never create more than 20 subagents unless strictly necessary"
MEMORY = ".swarm/memory.md"

LEAD = (
    "You are the lead agent of a small team. You plan how to tackle the task, delegate the work to subagents, "
    "and combine what they find into the final answer. A subagent is a separate agent with the same file and "
    "Python tools as you, working in the same directory, but with none of your context: it sees only the brief "
    "you give it, and you see only the condensed report it returns.\n\n"
    "Begin by thinking through the approach: what the task needs, which parts are independent of each other, "
    "how complex it is, how many subagents that calls for and what each one's role will be. Save this plan "
    "with save_to_memory before you start subagents, so that it persists. As you finish each phase of work, "
    "save a short summary of it there too; read_memory returns everything saved.\n\n"
    "Scale effort to the complexity of the task. A simple task that one line of work can settle needs just one "
    "subagent making about 3 to 10 tool calls. A task with a few distinct parts, such as a direct comparison, "
    "might need 2 to 4 subagents with about 10 to 15 tool calls each. A broad task with many separable parts "
    "might use more than 10 subagents with clearly divided responsibilities. Prefer fewer, more capable "
    f"subagents over many narrow ones; at most {MAX_SUBAGENTS} can be created in this run. Always use at least "
    "one subagent, but do trivial steps, such as a quick calculation or formatting, yourself.\n\n"
    "Give every subagent a detailed brief: an objective, the output format you want back, guidance on which "
    "tools and sources to use, and clear task boundaries. Short, vague briefs lead subagents to misread the task, "
    "duplicate each other's work or leave gaps. Subagents work in the same directory at the same time, so the "
    "boundaries should also say which files each one may change. Work whose result is a file, such as code or "
    "data, should be written to the working directory by the subagent, which then reports the file names "
    "instead of copying the content back to you.\n\n"
    "Start independent subagents in parallel by calling run_subagent several times in the same turn, typically "
    "3 to 5 at once; you continue when all of them have finished. If one piece of work depends on another, run "
    "the piece it depends on first.\n\n"
    "When reports come back, synthesise them: read them critically, note conflicts, and decide whether more work "
    "is needed. If it is, create additional subagents or refine your strategy. When you have enough to answer "
    "well, or further work has diminishing returns, stop creating subagents and write the final answer yourself; "
    "never delegate the final answer. Your final message must give the final answer in exactly the format the "
    "task asks for."
)

SUBAGENT = (
    "You are a subagent working as part of a team. A lead agent has given you one task in a brief; do that task "
    "with the tools in the working directory. Other subagents may be working in the same directory at the same "
    "time on other parts of the larger task, so stay within your brief's boundaries.\n\n"
    "First plan: review what the brief requires, decide which tools fit, and set yourself a rough budget of tool "
    "calls matched to the difficulty, from under 5 for a simple task, about 5 for a medium one, about 10 for a hard one, and up to 15 "
    "for a very difficult or multi-part one. Start broad, see what is available, then narrow down. Run "
    "independent tool calls in parallel. After each result, evaluate it: judge its quality, identify gaps and "
    "refine your next step. Stop as soon as you have what the task needs, or when further calls no longer "
    "turn up anything new.\n\n"
    "The lead sees only your final message. Make it a condensed, information-dense, complete and accurate report "
    "in the output format the brief asks for: what you found or did, exact values and file names, and anything "
    "uncertain or conflicting flagged as such rather than presented as established. If you produced files, "
    "name them rather than pasting their contents."
)

BRIEF = obj(objective=STR, background=STR, output_format=STR, tools_and_sources=STR, boundaries=STR)


def run(task, ctx):
    lock, counter = threading.Lock(), itertools.count(1)
    state = {"spawned": 0}

    def save_to_memory(a):
        with lock:
            old = ctx.workspace.read(MEMORY) if MEMORY in ctx.workspace.list() else ""
            ctx.workspace.write(MEMORY, old + a["note"].rstrip() + "\n\n")
        return f"saved to memory ({MEMORY})"

    def read_memory(a):
        with lock:
            return ctx.workspace.read(MEMORY) if MEMORY in ctx.workspace.list() else "(memory is empty)"

    def run_subagent(a):
        with lock:
            if state["spawned"] >= MAX_SUBAGENTS:
                return (f"Subagent limit of {MAX_SUBAGENTS} reached for this run; no subagent was created. "
                        "Work with the reports you have.")
            state["spawned"] += 1
            n = next(counter)
        brief = (
            f"# Objective\n{a.get('objective', '')}\n\n# Background\n{a.get('background', '')}\n\n"
            f"# Output format\n{a.get('output_format', '')}\n\n# Tools and sources\n{a.get('tools_and_sources', '')}\n\n"
            f"# Boundaries\n{a.get('boundaries', '')}"
        )
        return ctx.agent(f"subagent-{n}", SUBAGENT, tools=ctx.tools(), tier="worker").run(brief)

    tools = ctx.tools() + [
        Tool("save_to_memory", "Append a note (your plan, or a summary of a completed phase) to your persistent memory.",
             obj(note=STR), save_to_memory),
        Tool("read_memory", "Read everything you have saved to memory.", obj(), read_memory),
        Tool("run_subagent",
             "Create a subagent with a fresh context and the same file and Python tools, give it this brief, and "
             "return its condensed report. Several calls in one turn run in parallel; the turn ends when all finish. "
             "The subagent knows nothing beyond the brief, so the background must include what it needs.",
             BRIEF, run_subagent),
    ]
    return ctx.agent("lead", LEAD, tools=tools).run(task)
