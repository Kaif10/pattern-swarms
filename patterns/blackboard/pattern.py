"""Blackboard: specialists post to a shared board; a controller decides who goes next.

    task -> loop: [controller] reads board -> picks analyst | builder | verifier -> posts to board
         -> [finisher] reads board -> answer

Coordination happens through shared state rather than direct messages.
"""
CATEGORY = "swarm"
from swarmbench import STR, enum, obj
from swarmbench.helpers import SOLVER

ROLES = {
    "analyst": "You analyse: read the task and the materials, work out what is required, and record facts, constraints and a recommended approach. You do not produce the final deliverable.",
    "builder": "You build: produce the deliverable (code, computed results, the answer) using the tools, guided by what is on the board.",
    "verifier": "You verify: independently check what has been built or claimed (re-run, re-derive, test edge cases) and record exactly what is right and what is wrong.",
}
COMMON = (
    " You are one specialist among several working on a task through a shared blackboard. Your final "
    "message is posted to the board for the others, so make it precise and self-contained."
)
CONTROLLER = (
    "You coordinate specialists (analyst, builder, verifier) who solve a task through a shared blackboard. "
    "Read the board and choose who acts next and what they should do. Choose finish only when the board "
    "shows the task is solved and verified."
)
MAX_TURNS = 8


def run(task, ctx):
    board = []
    for turn in range(1, MAX_TURNS + 1):
        shown = "\n\n".join(board) or "(empty)"
        move = ctx.agent("controller", CONTROLLER, tools=[]).ask_json(
            f"# Task\n{task}\n\n# Blackboard\n{shown}", obj(instruction=STR, next=enum(*ROLES, "finish"))
        )
        role = move.get("next", "finish")
        if role not in ROLES:
            break
        post = ctx.agent(f"{role}-{turn}", ROLES[role] + COMMON, tier="worker").run(
            f"# Task\n{task}\n\n# Blackboard\n{shown}\n\n# Your instruction\n{move.get('instruction', '')}"
        )
        board.append(f"[{turn}] {role}:\n{post}")
    return ctx.agent("finisher", SOLVER).run(
        f"# Task\n{task}\n\n# Blackboard from the team\n" + ("\n\n".join(board) or "(empty)")
        + "\n\nGive the final answer, fixing anything the board shows is still wrong or unverified."
    )
