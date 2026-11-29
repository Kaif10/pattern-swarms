"""Reflexion: repeated fresh attempts; only a short written lesson carries from one trial to the next.

    loop: [actor, fresh context + clean workspace + lessons so far] -> [evaluator] -> passed? -> answer
                                   ^------- [reflector] writes a lesson -------'

Differs from evaluator_optimizer in that nothing is patched in place: each trial starts over.
Source: Shinn et al., Reflexion (arXiv 2303.11366).
"""
CATEGORY = "control"
from swarmbench import BOOL, STR, obj
from swarmbench.helpers import SOLVER

EVALUATOR = (
    "You evaluate another agent's attempt at a task. Inspect the working directory and run code to check "
    "the attempt against the task's requirements yourself. Say whether it fully passes and, if not, "
    "exactly what is wrong. Do not fix anything."
)
REFLECTOR = (
    "You write a short lesson for an agent that will retry a task from scratch with no memory of the "
    "failed attempt. Given the task, the attempt's final answer and an evaluator's findings, say what "
    "went wrong and what to do differently, in a few specific sentences."
)
TRIALS = 3


def run(task, ctx):
    lessons, answer, fork = [], "", ctx.workspace
    for trial in range(1, TRIALS + 1):
        fork = ctx.workspace.fork(f"trial{trial}")
        memory = "\n".join(f"- {x}" for x in lessons)
        answer = ctx.agent(f"actor-{trial}", SOLVER, workspace=fork).run(
            task + (f"\n\n# Lessons from earlier failed attempts at this task\n{memory}" if lessons else "")
        )
        verdict = ctx.agent(f"evaluator-{trial}", EVALUATOR, workspace=fork).ask_json(
            f"# Task\n{task}\n\n# The attempt's final answer\n{answer}", obj(findings=STR, passed=BOOL)
        )
        if verdict.get("passed", True) or trial == TRIALS:
            break
        lessons.append(ctx.agent(f"reflector-{trial}", REFLECTOR, tools=[]).run(
            f"# Task\n{task}\n\n# Final answer of the failed attempt\n{answer}\n\n# Evaluator's findings\n{verdict.get('findings', '')}"
        ))
    ctx.workspace.adopt(fork)
    return answer
