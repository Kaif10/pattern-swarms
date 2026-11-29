"""Tree search over attempts (LATS-style): expand promising attempts, score them, back up values, backtrack.

    root -> expand: [actor] x BRANCH on forked workspaces -> [value agent] scores each 0-10
         -> select next node by UCT -> expand again (improve it or take a different approach) -> ... -> best node

The only pattern that can abandon a line of work and return to an earlier, better state.
Sources: Zhou et al., LATS (arXiv 2310.04406); Yao et al., Tree of Thoughts (arXiv 2305.10601).
"""
CATEGORY = "control"
import math

from swarmbench import BOOL, INT, STR, obj
from swarmbench.helpers import SOLVER

BRANCH = 2
EXPANSIONS = 3
VALUER = (
    "You score another agent's attempt at a task. Inspect the working directory and run code to check it "
    "against the task's requirements yourself. Give a score from 0 (useless) to 10 (certainly fully correct), "
    "say what is wrong or unverified, and say whether it is complete and correct."
)


class Node:
    def __init__(self, ws, parent=None, answer="", critique=""):
        self.ws, self.parent, self.answer, self.critique = ws, parent, answer, critique
        self.children, self.visits, self.total, self.score = [], 0, 0.0, 0.0


def run(task, ctx):
    root = Node(ctx.workspace)
    nodes = []

    def expand(node, k):
        ws = node.ws.fork("node")
        history = ""
        if node.parent is not None:
            history = (
                f"\n\n# A previous attempt (its files are in your working directory)\nFinal answer:\n{node.answer}\n\n"
                f"# An evaluator's assessment of it ({node.score:.0f}/10)\n{node.critique}\n\n"
                + ("Improve on this attempt." if k == 0 else "Consider whether a different approach would do better than patching this one.")
            )
        answer = ctx.agent(f"actor-{len(nodes)}-{k}", SOLVER, workspace=ws).run(task + history)
        v = ctx.agent(f"valuer-{len(nodes)}-{k}", VALUER, workspace=ws).ask_json(
            f"# Task\n{task}\n\n# The attempt's final answer\n{answer}", obj(assessment=STR, score=INT, complete=BOOL)
        )
        child = Node(ws, node, answer, v.get("assessment", ""))
        child.score = float(min(10, max(0, v.get("score", 0) if isinstance(v.get("score"), int) else 0)))
        child.done = bool(v.get("complete")) and child.score >= 9
        return child

    for _ in range(EXPANSIONS):
        node = root
        while node.children:  # descend by UCT to a leaf
            parent = node
            node = max(parent.children, key=lambda c: c.total / max(c.visits, 1) / 10 + 1.0 * math.sqrt(math.log(parent.visits + 1) / max(c.visits, 1)))
        children = ctx.parallel([lambda k=k: expand(node, k) for k in range(BRANCH)])
        node.children = children
        nodes.extend(children)
        for child in children:  # back up
            n = child
            while n is not None:
                n.visits += 1
                n.total += child.score
                n = n.parent
        if any(c.done for c in children):
            break
    best = max(nodes, key=lambda n: (n.score, -nodes.index(n)))
    ctx.workspace.adopt(best.ws)
    return best.answer
