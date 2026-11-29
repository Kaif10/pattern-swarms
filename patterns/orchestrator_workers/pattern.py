"""A lead agent that decides at run time what to delegate to fresh-context workers.

    task -> [orchestrator + tools + delegate()] <-> [worker] x (as many as it chooses, parallel if called together)
         -> answer

Decomposition is dynamic and the lead keeps its own tools, so it can also just do the work.
"""
CATEGORY = "swarm"
from swarmbench.helpers import SOLVER, delegate_tool

ORCHESTRATOR = SOLVER + (
    " You can also delegate self-contained sub-tasks to worker agents. Delegation pays off for work that "
    "splits into independent pieces or would flood your context with reading; for small or tightly coupled "
    "work, do it yourself. You stay responsible for the result, so check what workers report."
)


def run(task, ctx):
    return ctx.agent("orchestrator", ORCHESTRATOR, tools=ctx.tools() + [delegate_tool(ctx)]).run(task)
