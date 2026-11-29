"""Cascade: try a single agent first; escalate to a multi-agent team only if an independent check fails.

    task -> [solver] -> [verifier] -> confident? -> answer
                                   -> otherwise [orchestrator + workers], given the attempt and the objections -> answer

Tests whether paying for a swarm only on the hard instances beats always or never using one.
Source: request-cascading results in "Rethinking the value of multi-agent workflow" (arXiv 2505.18286).
"""
CATEGORY = "swarm"
from swarmbench import BOOL, STR, obj
from swarmbench.helpers import SOLVER, delegate_tool

VERIFIER = (
    "You independently verify another agent's solution to a task. Inspect the working directory and run code "
    "to check it against every requirement yourself. Report concrete problems. Say you are confident only if "
    "you checked and found nothing wrong. Do not fix anything."
)
ESCALATED = SOLVER + (
    " A first attempt at this task failed verification. You can delegate self-contained sub-tasks to worker "
    "agents; use them where the work splits or needs an independent second look."
)


def run(task, ctx):
    answer = ctx.agent("solver", SOLVER).run(task)
    check = ctx.agent("verifier", VERIFIER).ask_json(
        f"# Task\n{task}\n\n# The solution's final answer\n{answer}", obj(problems=STR, confident=BOOL)
    )
    if check.get("confident", True):
        return answer
    return ctx.agent("escalation-lead", ESCALATED, tools=ctx.tools() + [delegate_tool(ctx)]).run(
        f"{task}\n\n# First attempt's final answer (its files are in the working directory)\n{answer}\n\n"
        f"# Problems the verifier found\n{check.get('problems', '')}"
    )
