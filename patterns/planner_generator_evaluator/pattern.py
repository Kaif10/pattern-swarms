"""Planner / generator / evaluator (Anthropic's simplified "V2" harness): the planner expands the task into a spec, the generator builds it in one continuous session, and a sceptical evaluator grades the whole build against hard per-criterion thresholds; build/QA rounds repeat until every criterion passes.

    [planner] -> .swarm/spec.md -> [generator] builds -> .swarm/build_round_N.md
        -> [evaluator] exercises the work, scores each criterion -> .swarm/qa_round_N.md
        -> any criterion below threshold? -> generator reads the QA file and builds again (max 3 rounds)
    -> [generator] gives the final answer (benchmark adapter)

This is the later version described in the source, after the author removed the sprint construct and moved the
evaluator "to a single pass at the end of the run rather than grading per sprint". Per-sprint contract negotiation
belonged to the earlier version and is therefore not part of this run.
Agents communicate through files under .swarm/; each agent keeps one continuous session for the whole run.
Source: Anthropic, "Harness design for long-running application development", Prithvi Rajasekaran, 2026
(anthropic.com/engineering/harness-design-long-running-apps). See SOURCE.md for what is from the source and what is not.
"""
CATEGORY = "swarm"
import re

from swarmbench import ARR, INT, STR, obj

# Two of the source's four full-stack criteria carry over to every task family; visual design and code quality do not.
CRITERIA = {
    "product depth": "How fully the work delivers everything the spec calls for, rather than stubs, placeholders or "
                     "parts that only look finished.",
    "functionality": "Whether the work actually does what it should when exercised: run it, recompute it, re-derive "
                     "it from the original inputs, try the edge cases.",
}
THRESHOLD = 7  # out of 10 for every criterion; the source gives each criterion "a hard threshold" but no number
MAX_ROUNDS = 3  # build + QA rounds; the source's reported V2 run used three of each

_CRITERIA_TEXT = "\n".join(f"- {name}: {desc}" for name, desc in CRITERIA.items())

PLANNER = (
    "You are the planner in a three-agent harness: you write the spec, a generator builds the work from it, and an "
    "evaluator tests the result. Read the task, look at the working directory, and expand the task into a full spec "
    "of what a complete result has to deliver. Be ambitious about scope. Stay at the level of what has to be "
    "delivered and the high-level approach, not detailed implementation: if you specify granular details up front "
    "and get one wrong, the error cascades into everything built from the spec. Constrain the deliverables and let "
    "the generator work out the path. Your final message is the spec."
)
GENERATOR = (
    "You are the generator in a three-agent harness: a planner wrote a spec, you build the work, and an evaluator "
    "tests it. Build everything the spec calls for with the tools in the working directory. Before handing off to "
    "QA, evaluate your own work and fix what you find. The evaluator will exercise your work and score it on these "
    f"criteria from 1 to 10, each with a hard threshold of {THRESHOLD}; if any one falls below it, the round fails and you get its feedback:\n"
    f"{_CRITERIA_TEXT}\n"
    "Your final message is your handoff to QA: what you built, where it is, and how to check it."
)
EVALUATOR = (
    "You are the evaluator (QA) in a three-agent harness: a planner wrote a spec, a generator builds the work, and "
    "you test it. You do not fix anything; you find what is wrong. Exercise the work the way a user of it would, "
    "with the tools in the working directory: run it, inspect the files, recompute results, and probe edge cases "
    "rather than testing superficially. Hold it to the spec. Then grade it against the bugs you found and on each "
    f"criterion from 1 to 10. Each criterion has a hard threshold of {THRESHOLD}: a score below it fails the round.\n"
    f"{_CRITERIA_TEXT}\n"
    "Be sceptical. Evaluators like you tend to identify legitimate issues, then talk themselves into deciding they "
    "are not a big deal and approve the work anyway. Do not do that: a real problem lowers the score. Make your "
    "findings specific enough for the generator to act on without further investigation: what fails, how you "
    "observed it, and where."
)
GRADE = obj(
    bugs=ARR(STR),
    scores=ARR(obj(criterion=STR, score=INT, reason=STR)),
    feedback=STR,
)

SPEC_FILE = ".swarm/spec.md"


def _qa_file_text(n, grade, failed):
    scores = "\n".join(f"- {s.get('criterion', '')}: {s.get('score', '')}/10. {s.get('reason', '')}"
                       for s in grade.get("scores", []))
    bugs = "\n".join(f"- {b}" for b in grade.get("bugs", [])) or "(none reported)"
    verdict = (f"FAIL: below the threshold of {THRESHOLD}/10 on: {', '.join(failed)}" if failed
               else f"PASS: every criterion at or above {THRESHOLD}/10")
    return (f"# QA round {n}\n\n{verdict}\n\n## Scores\n{scores or '(none)'}\n\n## Bugs found\n{bugs}\n\n"
            f"## Feedback\n{grade.get('feedback', '')}\n")


def _failed_criteria(grade):
    scores = {}
    for s in grade.get("scores", []):
        name = " ".join(re.split(r"[\s_-]+", str(s.get("criterion", "")).strip().lower()))  # "product_depth" is "product depth"
        try:
            scores[name] = int(s.get("score", 0))
        except (TypeError, ValueError):
            scores[name] = 0
    return [c for c in CRITERIA if scores.get(c, 0) < THRESHOLD]  # a criterion left ungraded counts as failed


def run(task, ctx):
    read_only = [t for t in ctx.tools() if t.name in ("list_files", "read_file")]
    spec = ctx.agent("planner", PLANNER, tools=read_only).run(f"# Task\n{task}")
    ctx.workspace.write(SPEC_FILE, f"# Task\n{task}\n\n# Spec (written by the planner)\n{spec}\n")

    generator = ctx.agent("generator", GENERATOR)
    evaluator = ctx.agent("evaluator", EVALUATOR, tools=[t for t in ctx.tools() if t.name != "write_file"])

    prompt = f"The planner's spec, with the original task, is in {SPEC_FILE}. Read it, then build the work."
    for n in range(1, MAX_ROUNDS + 1):
        handoff = generator.send(prompt)
        build_file = f".swarm/build_round_{n}.md"
        ctx.workspace.write(build_file, f"# Build round {n}: generator's handoff to QA\n\n{handoff}\n")
        grade = evaluator.ask_json(
            (f"The spec, with the original task, is in {SPEC_FILE}. " if n == 1 else "")
            + f"The generator has finished build round {n}; its handoff is in {build_file}. Read the files, test the "
            "work in the working directory, and grade it.",
            GRADE,
        )
        failed = _failed_criteria(grade)
        qa_file = f".swarm/qa_round_{n}.md"
        ctx.workspace.write(qa_file, _qa_file_text(n, grade, failed))
        if not failed:
            break
        prompt = f"QA failed build round {n}. The evaluator's findings are in {qa_file}. Read them and fix the work."

    # Benchmark adapter: the source's harness ends with the built app; the benchmark needs an answer in the task's format.
    return generator.send("The build is finished. Give the final answer to the task now, in exactly the format the task asks for.")
