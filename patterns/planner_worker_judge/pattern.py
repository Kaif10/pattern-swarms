"""Cursor's planner/worker/judge harness (FastRender browser): planners create tasks, workers grind, a judge ends each cycle.

    cycle: [planner, read-only] --create_task--> shared task list
                 +--spawn_subplanner(area)--> [sub-planner] (recursive, parallel)
           -> [worker] per task, in parallel, no coordination, writing straight into the one shared directory
           -> [judge] decides whether to continue -> continue? next cycle starts fresh (only the directory carries over)
    after the last cycle: [answer] reads the directory and states the final answer   (benchmark adapter)

No integrator: Cursor built one and removed it; workers resolve collisions themselves.
Sources: Wilson Lin, "Scaling long-running autonomous coding" (cursor.com/blog/scaling-agents, Jan 2026);
Simon Willison's interview with Wilson Lin (simonwillison.net/2026/Jan/23/fastrender/). See SOURCE.md.
"""
CATEGORY = "swarm"
import itertools
import threading

from swarmbench import BOOL, STR, Tool, obj

PLANNER = (
    "You are a planner in a system where planners create tasks and separate worker agents carry them out. "
    "Explore the working directory and the goal, then create tasks with the create_task tool. You never "
    "implement anything yourself. Workers each get only the text of one task: they do not see the goal, do "
    "not talk to each other and do not think about the big picture, so each task must be complete on its "
    "own. All workers run at the same time in the same directory, so divide the scope so that tasks overlap "
    "as little as possible. If a specific area is large enough to need its own planning, hand it to a "
    "sub-planner with spawn_subplanner instead of planning it yourself; several sub-planners called together "
    "run in parallel. When you have created the tasks, finish with a short summary of what you planned."
)
WORKER = (
    "You are a worker. You have picked up one task; focus entirely on completing it and keep going until it "
    "is done. You do not coordinate with other workers and need not think about the larger project. Other "
    "workers are changing the same working directory at the same time; if your work collides with a change "
    "someone else made, resolve it yourself. Put your result into the working directory: it is the only "
    "thing that is kept after you finish. End with a short note of what you changed."
)
JUDGE = (
    "You are the judge at the end of a work cycle. Planners created tasks for the goal below and workers "
    "carried them out in the working directory. Look at the working directory and decide whether work should "
    "continue with another cycle, or whether the goal has been met. That decision is your only job: do not "
    "change any files. If work continues, the next cycle starts fresh with new planners who see only the goal "
    "and the working directory."
)
ANSWER = (  # benchmark adapter, not part of the source architecture
    "The work on the task below has finished; its results are in the working directory. Read what you need "
    "and give the final answer in exactly the format the task asks for. Do not change any files."
)
MAX_CYCLES = 3          # source: cycles repeat until the judge stops; no number given
MAX_TASKS = 8           # per cycle; source runs hundreds of workers, scaled down for a few-minute run
MAX_SUBPLANNERS = 4     # per cycle; source gives no number
SUBPLANNER_DEPTH = 2    # planner -> sub-planner -> sub-sub-planner; source says recursive, no depth given


def run(task, ctx):
    read_only = [t for t in ctx.tools() if t.name in ("list_files", "read_file")]
    for cycle in range(1, MAX_CYCLES + 1):
        tasks, lock, ids = [], threading.Lock(), itertools.count(1)

        def create_task(args):
            with lock:
                if len(tasks) >= MAX_TASKS:
                    return f"Task limit of {MAX_TASKS} for this cycle reached; this task was not added."
                tasks.append(args["description"])
                return f"Task {len(tasks)} created."

        def planner_tools(depth):
            tools = read_only + [Tool("create_task", "Create one self-contained task for a worker.",
                                      obj(description=STR), create_task)]
            if depth < SUBPLANNER_DEPTH:
                tools.append(Tool("spawn_subplanner",
                                  "Start a sub-planner for one specific area. It explores and creates tasks for "
                                  "that area itself. Returns its summary.",
                                  obj(area=STR), lambda a, d=depth: spawn(a, d + 1)))
            return tools

        def spawn(args, depth):
            with lock:
                n = next(ids)
            if n > MAX_SUBPLANNERS:
                return f"Sub-planner limit of {MAX_SUBPLANNERS} for this cycle reached; plan this area yourself."
            return ctx.agent(f"subplanner-{cycle}-{n}", PLANNER, tools=planner_tools(depth)).run(
                f"# Overall goal\n{task}\n\n# The area you are planning\n{args['area']}"
            )

        ctx.agent(f"planner-{cycle}", PLANNER, tools=planner_tools(0)).run(f"# Goal\n{task}")
        ctx.parallel([
            lambda i=i, t=t: ctx.agent(f"worker-{cycle}-{i}", WORKER, tier="worker").run(t)
            for i, t in enumerate(list(tasks), 1)
        ])
        verdict = ctx.agent(f"judge-{cycle}", JUDGE, tools=[t for t in ctx.tools() if t.name != "write_file"]).ask_json(
            f"# Goal\n{task}", obj(reason=STR, continue_work=BOOL)
        )
        if not verdict.get("continue_work"):
            break
    return ctx.agent("answer", ANSWER, tools=read_only).run(task)
