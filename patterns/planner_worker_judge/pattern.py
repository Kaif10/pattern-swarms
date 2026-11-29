"""Cursor's long-running design: planners that never implement, isolated workers, and a judge that gates each cycle.

    cycle: [planner, read-only] -> tasks (large ones go to [sub-planner]s) -> [worker] per task, in parallel,
           no coordination between workers -> [judge] verifies -> done? -> answer
           otherwise the next cycle starts with a fresh planner and the judge's findings

No integrator role: Cursor built one and removed it as a bottleneck. Fresh planning each cycle counters drift.
Source: Cursor, "Scaling long-running autonomous coding" (cursor.com/blog/scaling-agents); used to build the
FastRender browser with hundreds of concurrent agents.
"""
CATEGORY = "swarm"
from swarmbench import ARR, BOOL, STR, obj
from swarmbench.helpers import SOLVER, WORKER

PLANNER = (
    "You are a planner. You explore the task and the working directory and produce tasks for worker agents; "
    "you never do the work yourself. Workers run at the same time in one shared working directory, each sees "
    "only its own task, and they do not talk to each other, so every task must be self-contained, must say "
    "exactly which files it owns, and must not depend on another task from this cycle. Mark a task as needing "
    "sub-planning only if it is too large for one worker. If the work does not split, return one task."
)
SUBPLANNER = PLANNER + " You are a sub-planner: you were handed one large task by another planner. Break it into worker tasks."
JUDGE = (
    "You are the judge at the end of a work cycle. Workers have just acted on the task in the working directory. "
    "Verify the result against the task's requirements yourself: run the code, re-derive answers, test edge cases. "
    "Do not fix anything. If everything is correct and complete, say so and give the final answer in exactly the "
    "format the task asks for. Otherwise say precisely what is wrong or missing; a new planner will act on it."
)
TASKS = obj(tasks=ARR(obj(description=STR, needs_subplanning=BOOL)))
MAX_CYCLES = 3
MAX_WORKERS = 6


def run(task, ctx):
    read_only = [t for t in ctx.tools() if t.name in ("list_files", "read_file")]
    findings, reports = "", []
    for cycle in range(1, MAX_CYCLES + 1):
        brief = f"# Task\n{task}" + (
            f"\n\n# The judge's findings after the previous cycle (work so far is in the working directory)\n{findings}" if findings else ""
        )
        planned = ctx.agent(f"planner-{cycle}", PLANNER, tools=read_only).ask_json(brief, TASKS).get("tasks", [])
        big = [t for t in planned if t.get("needs_subplanning")]
        split = ctx.parallel([
            lambda t=t: ctx.agent(f"subplanner-{cycle}", SUBPLANNER, tools=read_only).ask_json(
                f"{brief}\n\n# The large task to break down\n{t.get('description', '')}", TASKS
            ).get("tasks", [])
            for t in big
        ])
        jobs = [t.get("description", "") for t in planned if not t.get("needs_subplanning")]
        jobs += [t.get("description", "") for sub in split for t in sub]
        jobs = [j for j in jobs if j][:MAX_WORKERS]
        reports = ctx.parallel([
            lambda i=i, j=j: ctx.agent(f"worker-{cycle}-{i}", WORKER, tier="worker").run(
                f"# Overall task (for context)\n{task}\n\n# Your task\n{j}\n\n"
                "Other workers are acting on other tasks in this directory right now. Touch only what your task owns."
            )
            for i, j in enumerate(jobs, 1)
        ])
        merged = "\n\n".join(f"## {j}\n{r}" for j, r in zip(jobs, reports)) or "(no work was done)"
        verdict = ctx.agent(f"judge-{cycle}", JUDGE).ask_json(
            f"# Task\n{task}\n\n# Worker reports from this cycle\n{merged}", obj(findings=STR, done=BOOL, final_answer=STR)
        )
        if verdict.get("done") and verdict.get("final_answer"):
            return verdict["final_answer"]
        findings = verdict.get("findings", "")
    return ctx.agent("finisher", SOLVER).run(
        f"{task}\n\n# State of the work\nSeveral cycles of workers acted on this in the working directory. The last "
        f"judge found:\n{findings}\n\nFix what is still wrong and give the final answer."
    )
