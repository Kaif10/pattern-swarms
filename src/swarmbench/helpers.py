"""Prompts and building blocks shared by several patterns."""
from __future__ import annotations

import itertools

from .core import INT, STR, Context, Tool, obj
from .workspace import Workspace

SOLVER = (
    "You are solving a task autonomously. Use the tools to inspect files, write files and run Python "
    "in the working directory when that helps. Check your work before finishing. Your final message "
    "must give the final answer in exactly the format the task asks for."
)

WORKER = (
    "You are a worker agent handling one piece of a larger task for a coordinator. Do exactly the piece "
    "you are given, using the tools in the shared working directory. The coordinator sees only your final "
    "message, so make it a complete, factual report: what you did, what you found, exact values and file "
    "names, and anything you could not verify."
)

JUDGE = (
    "You are an impartial judge. You are shown a task and several candidate solutions. Choose the one "
    "most likely to be completely correct, reasoning from the task's requirements rather than from how "
    "confident a candidate sounds."
)


def pick_best(ctx: Context, task: str, answers: list[str], forks: list[Workspace], base: dict[str, str]) -> int:
    """Ask a judge to choose among candidate (answer, workspace) pairs. Returns the index."""
    blocks = [
        f"## Candidate {i}\nFinal answer:\n{a}\n\nFiles it changed:\n{w.changes(base)}"
        for i, (a, w) in enumerate(zip(answers, forks))
    ]
    verdict = ctx.agent("judge", JUDGE, tools=[]).ask_json(
        f"# Task\n{task}\n\n" + "\n\n".join(blocks) + "\n\nWhich candidate number is best?",
        obj(reason=STR, choice=INT),
    )
    choice = verdict.get("choice", 0)
    return choice if isinstance(choice, int) and 0 <= choice < len(answers) else 0


def delegate_tool(ctx: Context, depth: int = 1, counter=None) -> Tool:
    """Tool that spawns a sub-agent with a fresh context. depth > 1 lets sub-agents delegate further."""
    counter = counter or itertools.count(1)

    def run(args: dict) -> str:
        tools = ctx.tools() + ([delegate_tool(ctx, depth - 1, counter)] if depth > 1 else [])
        return ctx.agent(f"worker-{next(counter)}", WORKER, tools=tools, tier="worker").run(args["task"])

    return Tool(
        "delegate",
        "Hand a self-contained sub-task to a new agent that has the same file and Python tools but none of "
        "your context. Include everything it needs to know. Returns its final report. Several delegate calls "
        "in one turn run in parallel.",
        obj(task=STR),
        run,
    )
