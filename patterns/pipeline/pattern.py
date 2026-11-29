"""Fixed assembly line of roles, each handing a written artefact to the next.

    task -> [analyst] -> [implementer] -> [reviewer] -> [reporter] -> answer

No run-time routing at all: the cheapest structure to reason about, and the least adaptive.
"""
CATEGORY = "swarm"
STAGES = [
    ("analyst", "You are the analyst. Study the task and the working directory and write a brief for the implementer: what is required, relevant facts and files, pitfalls, and the approach to take. Do not produce the deliverable."),
    ("implementer", "You are the implementer. Using the analyst's brief, produce the deliverable with the tools: write the code, compute the results, derive the answer. Report exactly what you produced."),
    ("reviewer", "You are the reviewer. Independently check the implementer's work against the task (re-run, re-derive, test edge cases) and fix any defects you find directly. Report what you checked and what you changed."),
    ("reporter", "You are the reporter. Using everything so far, give the final answer in exactly the format the task asks for. Check the working directory if you need to confirm a detail."),
]
COMMON = " You are one stage in a pipeline; the next stage sees only the task and the written outputs of earlier stages."


def run(task, ctx):
    outputs, out = [], ""
    for name, system in STAGES:
        out = ctx.agent(name, system + COMMON).run(
            f"# Task\n{task}\n\n# Outputs of earlier stages\n" + ("\n\n".join(outputs) or "(you are first)")
        )
        outputs.append(f"## {name}\n{out}")
    return out
