"""Plan once, then execute the steps in order; each step runs in a fresh context.

    task -> [planner] -> steps -> [executor] per step (sequential, notes carried forward) -> [finisher] -> answer

The plan is never revised, so this measures how far an up-front plan gets you.
"""
CATEGORY = "swarm"
from swarmbench import ARR, STR, obj
from swarmbench.helpers import SOLVER, WORKER

PLANNER = (
    "You are a planner. Inspect the task (and the working directory if useful) and break it into a short "
    "ordered list of concrete steps for an executor that starts each step with no memory except the notes "
    "from earlier steps. Use as few steps as the task really needs; a simple task may need one."
)
MAX_STEPS = 8


def run(task, ctx):
    plan = ctx.agent("planner", PLANNER).ask_json(f"# Task\n{task}", obj(steps=ARR(STR)))
    steps = plan.get("steps", [])[:MAX_STEPS]
    notes = []
    for i, step in enumerate(steps, 1):
        report = ctx.agent(f"executor-{i}", WORKER, tier="worker").run(
            f"# Overall task\n{task}\n\n# Plan\n" + "\n".join(f"{n}. {s}" for n, s in enumerate(steps, 1))
            + "\n\n# Notes from completed steps\n" + ("\n\n".join(notes) or "(none yet)")
            + f"\n\n# Your job\nCarry out step {i} only: {step}"
        )
        notes.append(f"Step {i} ({step}):\n{report}")
    return ctx.agent("finisher", SOLVER).run(
        f"# Task\n{task}\n\n# Work already done by other agents\n" + ("\n\n".join(notes) or "(none)")
        + "\n\nVerify the work, fix anything wrong or missing, and give the final answer."
    )
