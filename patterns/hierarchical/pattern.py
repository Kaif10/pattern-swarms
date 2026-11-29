"""Three-level tree: a manager with no hands-on tools, leads who may delegate again, and workers.

    task -> [manager: delegate only] -> [lead + tools + delegate] -> [worker + tools]
         -> answer

Tests whether a pure-coordination layer helps or just adds lossy hand-offs.
"""
CATEGORY = "swarm"
from swarmbench.helpers import delegate_tool

MANAGER = (
    "You are a manager coordinating a team. You cannot touch files or run code yourself; your only tool is "
    "delegation to team leads, who can work directly and can delegate further. They share one working "
    "directory but know nothing except what you tell them, so brief them fully. Check their reports against "
    "the task, send follow-up work if something is missing or unverified, and finish with the final answer "
    "in exactly the format the task asks for."
)


def run(task, ctx):
    return ctx.agent("manager", MANAGER, tools=[delegate_tool(ctx, depth=2)]).run(task)
