"""Mixture-of-Agents: layers of proposers, each layer reading the previous layer's answers; an aggregator synthesises.

    task -> [proposer] x W -> [proposer sees all of layer 1] x W -> ... -> [aggregator] -> answer

Unlike self_consistency the last step merges rather than picks, and proposers re-propose after
seeing peers. With one model for every agent this is the "Self-MoA" setting.
Sources: Wang et al. (arXiv 2406.04692); Self-MoA (arXiv 2502.00674).
"""
CATEGORY = "control"
from swarmbench.helpers import SOLVER

WIDTH = 3
LAYERS = 2
AGGREGATOR = SOLVER + (
    " You are given several agents' attempts at this task. Some of it may be wrong or contradictory: "
    "weigh it critically, verify what you rely on, and do not simply copy the majority. The working "
    "directory is in its original state, so create any required files yourself."
)


def _show(answers, forks, base):
    return "\n\n".join(
        f"## Attempt {i}\nFinal answer:\n{a}\n\nFiles it changed:\n{w.changes(base)}"
        for i, (a, w) in enumerate(zip(answers, forks))
    )


def run(task, ctx):
    base = ctx.workspace.snapshot()
    forks = [ctx.workspace.fork(f"proposer{i}") for i in range(WIDTH)]
    answers = ctx.parallel([
        lambda i=i: ctx.agent(f"proposer-1-{i}", SOLVER, workspace=forks[i]).run(task) for i in range(WIDTH)
    ])
    for layer in range(2, LAYERS + 1):
        shown = _show(answers, forks, base)
        answers = ctx.parallel([
            lambda i=i: ctx.agent(f"proposer-{layer}-{i}", SOLVER, workspace=forks[i]).run(
                f"{task}\n\n# Attempts from the previous round (attempt {i} was made in your working directory)\n{shown}\n\n"
                "Evaluate these critically, then produce your own best solution."
            )
            for i in range(WIDTH)
        ])
    return ctx.agent("aggregator", AGGREGATOR).run(f"{task}\n\n# Attempts by other agents\n{_show(answers, forks, base)}")
