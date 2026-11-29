"""Ensemble: N independent solvers in isolated workspaces, then a judge picks one.

    task -> [solver] x N (parallel, no communication) -> [judge] -> answer

Tests whether redundancy alone (no decomposition, no roles) buys accuracy.
"""
CATEGORY = "control"
from swarmbench.helpers import SOLVER, pick_best

N = 3


def run(task, ctx):
    base = ctx.workspace.snapshot()
    forks = [ctx.workspace.fork(f"solver{i}") for i in range(N)]
    answers = ctx.parallel([
        lambda i=i: ctx.agent(f"solver-{i}", SOLVER, workspace=forks[i]).run(task) for i in range(N)
    ])
    best = pick_best(ctx, task, answers, forks, base)
    ctx.workspace.adopt(forks[best])
    return answers[best]
