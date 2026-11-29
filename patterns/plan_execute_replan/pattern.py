"""Plan, execute one step, then re-plan the remainder in light of what happened.

    task -> [planner] -> steps
         -> loop: [executor] does next step -> [replanner] revises remaining steps or declares done
         -> [finisher] -> answer

Same as planner_executor plus a feedback edge, to isolate the value of re-planning.
"""
CATEGORY = "swarm"
from swarmbench import ARR, BOOL, STR, obj
from swarmbench.helpers import SOLVER, WORKER

PLANNER = (
    "You are a planner. Inspect the task (and the working directory if useful) and break it into a short "
    "ordered list of concrete steps for an executor that starts each step with no memory except the notes "
    "from earlier steps. Use as few steps as the task really needs."
)
REPLANNER = (
    "You are a re-planner. Given a task, the steps completed so far with their reports, and the steps still "
    "planned, decide what should happen next. Drop steps that are no longer needed, add steps for problems "
    "the reports reveal, and set done=true only when the task is fully solved and verified."
)
MAX_STEPS = 10


def run(task, ctx):
    remaining = ctx.agent("planner", PLANNER).ask_json(f"# Task\n{task}", obj(steps=ARR(STR))).get("steps", [])
    notes = []
    while remaining and len(notes) < MAX_STEPS:
        step = remaining.pop(0)
        report = ctx.agent(f"executor-{len(notes) + 1}", WORKER, tier="worker").run(
            f"# Overall task\n{task}\n\n# Notes from completed steps\n" + ("\n\n".join(notes) or "(none yet)")
            + f"\n\n# Your job\nCarry out this step only: {step}"
        )
        notes.append(f"Step {len(notes) + 1} ({step}):\n{report}")
        verdict = ctx.agent("replanner", REPLANNER, tools=[]).ask_json(
            f"# Task\n{task}\n\n# Completed\n" + "\n\n".join(notes)
            + "\n\n# Still planned\n" + ("\n".join(f"- {s}" for s in remaining) or "(nothing)"),
            obj(done=BOOL, remaining_steps=ARR(STR)),
        )
        if verdict.get("done"):
            break
        remaining = verdict.get("remaining_steps", remaining)
    return ctx.agent("finisher", SOLVER).run(
        f"# Task\n{task}\n\n# Work already done by other agents\n" + ("\n\n".join(notes) or "(none)")
        + "\n\nVerify the work, fix anything wrong or missing, and give the final answer."
    )
