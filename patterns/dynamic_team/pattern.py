"""AgentVerse-style recruitment: a recruiter invents the team for this task, and re-staffs it if the result fails review.

    loop: [recruiter] -> expert roles -> [expert] x K advise in parallel -> [solver] acts on the advice
          -> [evaluator] -> solved? -> answer ; otherwise feedback goes back to the recruiter

The only pattern whose roles are generated per task rather than fixed in the code.
Source: Chen et al., AgentVerse (arXiv 2308.10848).
"""
CATEGORY = "swarm"
from swarmbench import ARR, BOOL, STR, obj
from swarmbench.helpers import SOLVER

RECRUITER = (
    "You staff a team for a task. Decide which few experts would contribute most to solving it and "
    "describe each: a role name and the specific expertise and viewpoint they bring. If an earlier team's "
    "result was rejected, pick experts suited to fixing what went wrong."
)
EVALUATOR = (
    "You evaluate a solution to a task. Inspect the working directory and run code to check it against the "
    "task's requirements yourself. Say whether it is fully solved and, if not, exactly what is wrong. Do not fix anything."
)
MAX_EXPERTS = 3
ROUNDS = 2


def run(task, ctx):
    solver = ctx.agent("solver", SOLVER)
    feedback, answer = "", ""
    for rnd in range(1, ROUNDS + 1):
        team = ctx.agent("recruiter", RECRUITER, tools=[]).ask_json(
            f"# Task\n{task}" + (f"\n\n# Current solution's final answer\n{answer}\n\n# Why it was rejected\n{feedback}" if feedback else ""),
            obj(experts=ARR(obj(role=STR, expertise=STR))),
        ).get("experts", [])[:MAX_EXPERTS]
        advice = ctx.parallel([
            lambda e=e: ctx.agent(f"expert-{rnd}-{e.get('role', 'expert')}", (
                f"You are an expert: {e.get('role', '')}. {e.get('expertise', '')} You advise a solver agent who will do "
                "the actual work. You may inspect the working directory and run code to inform your advice, but do not "
                "modify files. Give concrete, specific guidance from your area of expertise."
            ), tier="worker").run(
                f"# Task\n{task}" + (f"\n\n# Problem found in the current solution\n{feedback}" if feedback else "")
            )
            for e in team
        ])
        briefing = "\n\n".join(f"## {e.get('role', 'expert')}\n{a}" for e, a in zip(team, advice)) or "(no advice)"
        answer = solver.send(
            (task if rnd == 1 else f"Your solution was reviewed and rejected:\n{feedback}")
            + f"\n\n# Advice from experts\n{briefing}\n\nUse what is sound in this advice and give your final answer in the required format."
        )
        verdict = ctx.agent(f"evaluator-{rnd}", EVALUATOR).ask_json(
            f"# Task\n{task}\n\n# The solution's final answer\n{answer}", obj(findings=STR, solved=BOOL)
        )
        if verdict.get("solved", True):
            break
        feedback = verdict.get("findings", "")
    return answer
