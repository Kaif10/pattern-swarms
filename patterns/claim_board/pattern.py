"""Orchestrator-less swarm: identical agents coordinate only through a shared board of claimable work items.

    [agent] x N, same prompt, same shared workspace, in parallel:
        read board -> post items if needed -> claim one (fails if taken) -> do it -> mark done -> repeat
    -> one more identical agent reads the finished board -> answer

Nobody plans for anyone else; mutual exclusion on claims is the only coordination.
Sources: N. Carlini, "Building a C compiler with a team of parallel Claudes" (lock files in git);
Cursor, "Scaling long-running autonomous coding" (reports this flat shape failing at scale).
"""
CATEGORY = "swarm"
import threading

from swarmbench import INT, STR, Tool, obj
from swarmbench.helpers import SOLVER

N = 3
AGENT = (
    "You are one of several identical agents working on a task at the same time in one shared working "
    "directory. There is no leader. The only way to coordinate is the shared board. Start by reading it. "
    "If it does not yet break the task into work items, post them (check first: someone may have just done "
    "so). Then repeatedly claim an unclaimed item, do it, and mark it done with a precise note of the result. "
    "A claim fails if someone else holds the item; pick another. Do not redo items others have done, but do "
    "post new items for problems you notice. When nothing is left to claim, stop and reply with a short summary."
)


class Board:
    def __init__(self):
        self.items, self.lock = [], threading.Lock()

    def tools(self, me):
        def read(a):
            with self.lock:
                return "\n".join(
                    f"{i}: [{it['state']}{' by ' + it['owner'] if it['owner'] else ''}] {it['title']}"
                    + (f" -> {it['result']}" if it["result"] else "")
                    for i, it in enumerate(self.items)
                ) or "(board is empty)"

        def post(a):
            with self.lock:
                self.items.append({"title": a["title"], "state": "open", "owner": "", "result": ""})
                return f"posted as item {len(self.items) - 1}"

        def claim(a):
            with self.lock:
                if not 0 <= a["item"] < len(self.items):
                    return "no such item"
                it = self.items[a["item"]]
                if it["state"] != "open":
                    return f"claim failed: item is {it['state']} by {it['owner']}"
                it.update(state="claimed", owner=me)
                return "claimed"

        def done(a):
            with self.lock:
                if not 0 <= a["item"] < len(self.items):
                    return "no such item"
                self.items[a["item"]].update(state="done", owner=me, result=a["result"])
                return "marked done"

        return [
            Tool("board_read", "Read the shared board of work items.", obj(), read),
            Tool("board_post", "Add a work item to the shared board.", obj(title=STR), post),
            Tool("board_claim", "Claim an open work item so nobody else takes it.", obj(item=INT), claim),
            Tool("board_done", "Mark a work item done and record its result for the others.", obj(item=INT, result=STR), done),
        ]


def run(task, ctx):
    board = Board()
    ctx.parallel([
        lambda i=i: ctx.agent(f"agent-{i}", AGENT, tools=ctx.tools() + board.tools(f"agent-{i}")).run(f"# Task\n{task}")
        for i in range(N)
    ])
    closer = "closer"
    return ctx.agent(closer, SOLVER, tools=ctx.tools() + board.tools(closer)).run(
        f"{task}\n\nSeveral agents have been working on this in the working directory and have now stopped. "
        "Read the board to see what they did, verify the result, fix anything wrong or missing, and give the final answer."
    )
