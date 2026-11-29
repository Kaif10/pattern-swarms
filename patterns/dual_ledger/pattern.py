"""Magentic-One style orchestrator: a task ledger (facts, guesses, plan), a per-step progress ledger, and a stall counter.

    [orchestrator] writes task ledger -> loop: progress ledger {done? progressing? looping? next, instruction}
         -> [specialist] acts -> report ...   stalled too long -> rewrite the task ledger and start over
         -> [finisher] -> answer

Re-planning is triggered by measured lack of progress, and revises beliefs as well as the plan.
Source: Fourney et al., Magentic-One (arXiv 2411.04468).
"""
CATEGORY = "swarm"
from swarmbench import ARR, BOOL, STR, enum, obj
from swarmbench.helpers import SOLVER

SPECIALISTS = {
    "investigator": "You investigate: read files and data, gather and report the facts the team needs. You do not produce the deliverable.",
    "builder": "You build: write code, compute results and produce the deliverable with the tools.",
    "checker": "You check: independently test or re-derive what the team has produced and report exactly what is right and wrong.",
}
COMMON = " You are a specialist directed by an orchestrator, who sees only your final message. Report precisely."
ORCHESTRATOR = (
    "You are the orchestrator of a small team (investigator, builder, checker). You cannot use tools "
    "yourself. You keep the team's ledgers honest: record only what is actually established, and judge "
    "progress from the specialists' reports, not from what was intended."
)
LEDGER = obj(facts=ARR(STR), guesses=ARR(STR), plan=ARR(STR))
PROGRESS = obj(reasoning=STR, is_done=BOOL, is_progressing=BOOL, is_looping=BOOL, next=enum(*SPECIALISTS), instruction=STR)
MAX_STEPS = 10
MAX_STALLS = 2


def _fmt(ledger):
    return "\n".join(f"{k.capitalize()}:\n" + "\n".join(f"- {x}" for x in ledger.get(k, [])) for k in ("facts", "guesses", "plan"))


def run(task, ctx):
    ledger = ctx.agent("orchestrator", ORCHESTRATOR, tools=[]).ask_json(
        f"# Task\n{task}\n\nWrite the initial task ledger: facts given, educated guesses to verify, and a plan.", LEDGER
    )
    reports, stalls = [], 0
    for step in range(1, MAX_STEPS + 1):
        log = "\n\n".join(reports) or "(nothing yet)"
        p = ctx.agent("orchestrator", ORCHESTRATOR, tools=[]).ask_json(
            f"# Task\n{task}\n\n# Task ledger\n{_fmt(ledger)}\n\n# Reports so far\n{log}\n\n"
            "Fill in the progress ledger: is the task fully solved and verified, is the team making progress, "
            "is it repeating itself, and who should act next with what instruction.", PROGRESS
        )
        if p.get("is_done"):
            break
        stalls = stalls + 1 if (p.get("is_looping") or not p.get("is_progressing")) else max(0, stalls - 1)
        if stalls > MAX_STALLS:
            ledger = ctx.agent("orchestrator", ORCHESTRATOR, tools=[]).ask_json(
                f"# Task\n{task}\n\n# Old task ledger\n{_fmt(ledger)}\n\n# Reports so far\n{log}\n\n"
                "The team has stalled. Rewrite the ledger: move what the reports established into facts, drop or "
                "revise guesses that proved wrong, and write a new plan that avoids what did not work.", LEDGER
            )
            reports, stalls = [f"(Earlier reports were folded into the task ledger after a stall at step {step}.)"], 0
            continue
        role = p.get("next") if p.get("next") in SPECIALISTS else "builder"
        report = ctx.agent(f"{role}-{step}", SPECIALISTS[role] + COMMON, tier="worker").run(
            f"# Task\n{task}\n\n# Task ledger\n{_fmt(ledger)}\n\n# Your instruction\n{p.get('instruction', '')}"
        )
        reports.append(f"[{step}] {role}: {report}")
    return ctx.agent("finisher", SOLVER).run(
        f"# Task\n{task}\n\n# Team ledger\n{_fmt(ledger)}\n\n# Team reports\n" + ("\n\n".join(reports) or "(none)")
        + "\n\nGive the final answer, fixing anything still wrong or unverified."
    )
