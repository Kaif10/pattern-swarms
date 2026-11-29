"""Baseline: one agent in a tool loop. Every swarm has to beat this to justify its cost.

    task -> [solver + tools] -> answer
"""
CATEGORY = "baseline"
from swarmbench.helpers import SOLVER


def run(task, ctx):
    return ctx.agent("solver", SOLVER).run(task)
