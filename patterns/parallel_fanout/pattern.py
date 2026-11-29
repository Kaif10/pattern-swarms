"""Map-reduce: split into independent sub-tasks up front, run them all at once, merge.

    task -> [splitter] -> sub-tasks -> [worker] x K (parallel, shared workspace) -> [reducer] -> answer

Static decomposition with maximum parallelism: fast when the task really is separable.
"""
CATEGORY = "swarm"
from swarmbench import ARR, STR, obj
from swarmbench.helpers import SOLVER, WORKER

SPLITTER = (
    "You split a task into sub-tasks that separate agents will carry out at the same time, in a shared "
    "working directory, without seeing each other's progress. Each sub-task must therefore be independent "
    "and fully self-contained, and none may depend on another's output. If the task does not split that "
    "way, return a single sub-task covering all of it."
)
MAX_WORKERS = 5


def run(task, ctx):
    subtasks = ctx.agent("splitter", SPLITTER).ask_json(f"# Task\n{task}", obj(subtasks=ARR(STR))).get("subtasks", [])
    subtasks = subtasks[:MAX_WORKERS]
    reports = ctx.parallel([
        lambda i=i, s=s: ctx.agent(f"worker-{i}", WORKER, tier="worker").run(
            f"# Overall task (for context)\n{task}\n\n# Your sub-task\n{s}\n\n"
            "Other agents are working on other sub-tasks in the same directory right now; do not modify files outside your sub-task."
        )
        for i, s in enumerate(subtasks, 1)
    ])
    merged = "\n\n".join(f"## Sub-task {i}: {s}\n{r}" for i, (s, r) in enumerate(zip(subtasks, reports), 1))
    return ctx.agent("reducer", SOLVER).run(
        f"# Task\n{task}\n\n# Reports from agents who each did one part\n{merged or '(none)'}\n\n"
        "Combine their work, resolve conflicts and gaps, verify, and give the final answer."
    )
