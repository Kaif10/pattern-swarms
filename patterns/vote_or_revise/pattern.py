"""Judge-free consensus: every round each agent either submits a new answer or votes for an existing one.

    task -> [agent] x N (parallel) -> loop: each sees all current answers -> new answer | vote
         -> stops when everyone votes in the same round -> plurality winner's answer

No judge and no fixed round count; a new answer resets the vote.
Sources: MassGen (github.com/Leezekun/MassGen); decision-protocol study (arXiv 2502.19130).
"""
CATEGORY = "swarm"
from collections import Counter

from swarmbench import INT, STR, enum, obj
from swarmbench.helpers import SOLVER

N = 3
MAX_ROUNDS = 3


def run(task, ctx):
    base = ctx.workspace.snapshot()
    forks = [ctx.workspace.fork(f"agent{i}") for i in range(N)]
    agents = [ctx.agent(f"agent-{i}", SOLVER, workspace=forks[i]) for i in range(N)]
    answers = ctx.parallel([lambda a=a: a.run(task) for a in agents])
    votes = [0] * N
    for _ in range(MAX_ROUNDS):
        shown = "\n\n".join(
            f"## Answer {j}{' (yours)' if False else ''}\n{answers[j]}\n\nFiles changed:\n{forks[j].changes(base)}" for j in range(N)
        )

        def decide(i):
            return agents[i].ask_json(
                f"Current answers from all agents (yours is answer {i}):\n\n{shown}\n\n"
                "Check the answers against the task. If one of them is fully correct, vote for it (you may vote "
                "for your own). If none is, fix your own solution with the tools and submit it as a new answer.",
                obj(reasoning=STR, action=enum("vote", "new_answer"), vote_for=INT, new_answer=STR),
            )

        moves = ctx.parallel([lambda i=i: decide(i) for i in range(N)])
        revised = False
        for i, m in enumerate(moves):
            if m.get("action") == "new_answer" and m.get("new_answer"):
                answers[i], revised = m["new_answer"], True
            elif isinstance(m.get("vote_for"), int) and 0 <= m["vote_for"] < N:
                votes[i] = m["vote_for"]
            else:
                votes[i] = i
        if not revised:
            break
    winner = min(range(N), key=lambda j: (-Counter(votes)[j], j))
    ctx.workspace.adopt(forks[winner])
    return answers[winner]
