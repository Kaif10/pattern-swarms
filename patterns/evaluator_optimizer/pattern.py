"""Generator and critic in a loop: solve, get an independent review, revise.

    task -> [generator] -> [critic, fresh context each round] -> approved? -> answer
                 ^---------------- feedback ---------------------'

The critic sees the work cold, without the generator's reasoning, which is the point.
"""
CATEGORY = "swarm"
from swarmbench import BOOL, STR, obj
from swarmbench.helpers import SOLVER

CRITIC = (
    "You are an independent reviewer. You are given a task and another agent's final answer, and you can "
    "inspect the working directory and run code. Check the work against the task's requirements yourself "
    "rather than trusting the answer: re-derive results, run the code, test edge cases. Approve only if you "
    "found no real defect. Otherwise give specific, actionable feedback. Do not fix things yourself."
)
MAX_ROUNDS = 3


def run(task, ctx):
    generator = ctx.agent("generator", SOLVER)
    answer = generator.run(task)
    for round_no in range(1, MAX_ROUNDS + 1):
        review = ctx.agent(f"critic-{round_no}", CRITIC).ask_json(
            f"# Task\n{task}\n\n# The agent's final answer\n{answer}", obj(feedback=STR, approved=BOOL)
        )
        if review.get("approved", True):
            break
        answer = generator.send(
            f"A reviewer checked your work and did not approve it:\n\n{review.get('feedback', '')}\n\n"
            "Address what is valid in this feedback, then give your final answer again in the required format."
        )
    return answer
