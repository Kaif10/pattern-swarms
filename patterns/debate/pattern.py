"""Multi-agent debate: solve independently, read each other's answers, revise, then a judge picks.

    task -> [debater] x N (parallel) -> each sees the others' answers and revises (x ROUNDS) -> [judge] -> answer

self_consistency plus cross-talk, to isolate what the exchange of answers adds.
"""
CATEGORY = "swarm"
from swarmbench.helpers import SOLVER, pick_best

N = 3
ROUNDS = 1


def run(task, ctx):
    base = ctx.workspace.snapshot()
    forks = [ctx.workspace.fork(f"debater{i}") for i in range(N)]
    agents = [ctx.agent(f"debater-{i}", SOLVER, workspace=forks[i]) for i in range(N)]
    answers = ctx.parallel([lambda a=a: a.run(task) for a in agents])
    for _ in range(ROUNDS):
        def revise(i):
            others = "\n\n".join(f"## Agent {j}\n{answers[j]}" for j in range(N) if j != i)
            return agents[i].send(
                "Other agents solved the same task independently. Their final answers:\n\n" + others
                + "\n\nWhere they differ from yours, work out who is right by checking, not by counting votes. "
                "Then give your final answer again in the required format (unchanged if you still stand by it)."
            )
        answers = ctx.parallel([lambda i=i: revise(i) for i in range(N)])
    best = pick_best(ctx, task, answers, forks, base)
    ctx.workspace.adopt(forks[best])
    return answers[best]
