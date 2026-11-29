"""Population search: generate candidates, rank them by pairwise Elo matches, evolve the best, rank again.

    task -> [generator] x P -> round-robin [judge] matches -> Elo
         -> [evolver] improves each of the top K using the judges' critiques -> matches again -> top Elo wins

The only pattern that keeps a ranked population rather than one line of work.
Source: Gottweis et al., AI co-scientist (arXiv 2502.18864).
"""
CATEGORY = "swarm"
import itertools

from swarmbench import STR, enum, obj
from swarmbench.helpers import JUDGE, SOLVER

POPULATION = 4
SURVIVORS = 2
GENERATIONS = 1


def _rank(ctx, task, cands, base):
    """Round-robin pairwise matches. Returns (indices best-first, critiques per candidate)."""
    pairs = list(itertools.combinations(range(len(cands)), 2))

    def match(a, b):
        show = lambda c: f"Final answer:\n{c['answer']}\n\nFiles changed:\n{c['ws'].changes(base, 4000)}"
        return ctx.agent("match-judge", JUDGE, tools=[]).ask_json(
            f"# Task\n{task}\n\n## Candidate A\n{show(cands[a])}\n\n## Candidate B\n{show(cands[b])}\n\n"
            "Which is more likely to be completely correct? Name the weaknesses of each.",
            obj(weaknesses_a=STR, weaknesses_b=STR, winner=enum("A", "B")),
        )

    results = ctx.parallel([lambda p=p: match(*p) for p in pairs])
    elo = [1200.0] * len(cands)
    critiques = [[] for _ in cands]
    for (a, b), r in zip(pairs, results):
        score_a = 1.0 if r.get("winner", "A") == "A" else 0.0
        expected_a = 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400))
        elo[a] += 32 * (score_a - expected_a)
        elo[b] -= 32 * (score_a - expected_a)
        critiques[a].append(r.get("weaknesses_a", ""))
        critiques[b].append(r.get("weaknesses_b", ""))
    return sorted(range(len(cands)), key=lambda i: (-elo[i], i)), critiques


def run(task, ctx):
    base = ctx.workspace.snapshot()

    def generate(i):
        ws = ctx.workspace.fork(f"cand{i}")
        return {"ws": ws, "answer": ctx.agent(f"generator-{i}", SOLVER, workspace=ws).run(task)}

    cands = ctx.parallel([lambda i=i: generate(i) for i in range(POPULATION)])
    order, critiques = _rank(ctx, task, cands, base)
    for gen in range(1, GENERATIONS + 1):
        top = order[:SURVIVORS]

        def evolve(i):
            ws = cands[i]["ws"].fork(f"gen{gen}")
            answer = ctx.agent(f"evolver-{gen}-{i}", SOLVER, workspace=ws).run(
                f"{task}\n\n# An earlier attempt (its files are in your working directory)\nFinal answer:\n{cands[i]['answer']}\n\n"
                "# Weaknesses judges saw in it\n" + "\n".join(f"- {c}" for c in critiques[i] if c)
                + "\n\nProduce an improved solution. Check each criticism: fix the valid ones, ignore the mistaken ones."
            )
            return {"ws": ws, "answer": answer}

        cands = [cands[i] for i in top] + ctx.parallel([lambda i=i: evolve(i) for i in top])
        order, critiques = _rank(ctx, task, cands, base)
    best = cands[order[0]]
    ctx.workspace.adopt(best["ws"])
    return best["answer"]
