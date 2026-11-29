"""Decentralised peers that pass control to one another; no agent is in charge.

    task -> [peer] --handoff(to, message)--> [peer] --handoff--> ... -> whoever stops without handing off answers

Routing is a local decision by whichever agent currently holds the task.
"""
CATEGORY = "swarm"
from swarmbench import STR, Tool, enum, obj

PEERS = {
    "analyst": "You are strongest at understanding requirements, reading materials and reasoning carefully about what the right answer must look like.",
    "builder": "You are strongest at producing things: writing code, computing results, constructing solutions.",
    "checker": "You are strongest at finding faults: testing, re-deriving results, and checking output against requirements.",
}
COMMON = (
    " You are one of several peer agents ({peers}) working on a task in a shared working directory; exactly "
    "one of you is active at a time. Do the part you are suited to. If another peer should take over, call "
    "handoff with a message telling them what is done and what is left, then end your turn. If the task is "
    "completely solved and checked, do not hand off: end with the final answer in exactly the format the task asks for."
)
MAX_HANDOFFS = 8


def run(task, ctx):
    log, current, answer = [], "analyst", ""
    for hop in range(MAX_HANDOFFS + 1):
        state = {}

        def handoff(args):
            state.update(args)
            return f"Control passes to {args['to']} when you end your turn. End it now."

        others = [p for p in PEERS if p != current]
        tools = ctx.tools()
        if hop < MAX_HANDOFFS:
            tools.append(Tool("handoff", "Pass control of the task to another peer.", obj(to=enum(*others), message=STR), handoff))
        answer = ctx.agent(f"{current}-{hop}", PEERS[current] + COMMON.format(peers=", ".join(PEERS)), tools=tools).run(
            f"# Task\n{task}\n\n# Hand-off log so far\n" + ("\n\n".join(log) or "(you are first)")
            + ("" if hop < MAX_HANDOFFS else "\n\nNo more hand-offs are possible: you must give the final answer.")
        )
        if state.get("to") not in PEERS:
            break
        log.append(f"{current} -> {state['to']}: {state.get('message', '')}")
        current = state["to"]
    return answer
