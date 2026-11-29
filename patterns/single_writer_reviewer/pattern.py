"""Cognition's single-writer design: one agent owns every write, read-only helpers answer questions, a clean-context reviewer sees only the diff.

    task -> [writer + tools + investigate()] <-> [helper, read-only, none of the writer's context, one at a time]
         -> diff + answer -> [reviewer, fresh context, no task, read-only] -> findings
         -> [writer] filters findings with its full context -> fixes the ones it keeps
         -> (fresh reviewer again, until no findings or nothing kept; safety cap MAX_ROUNDS)
         -> answer

"Multiple agents contribute intelligence to a task while writes stay single-threaded": only the writer gets
write_file and run_python on the graded workspace; helpers and reviewers get list_files and read_file only.
The reviewer shares no context with the writer and is not given the task ("reason backward from the
implementation without the spec ... only look at the diff"); the writer uses its broader context to filter
what comes back. Sources: Walden Yan (Cognition), "Don't Build Multi-Agents" (2025) and "Multi-Agents: What's
Actually Working" (2026). See SOURCE.md for the evidence behind each step.
"""
CATEGORY = "swarm"
import difflib
import itertools
import threading

from swarmbench import ARR, BOOL, STR, Tool, obj
from swarmbench.helpers import SOLVER

WRITER = SOLVER + (
    " You are the only agent that can change anything; other agents only contribute information. You can "
    "hand a well-defined question to a helper agent with the investigate tool. A helper can list and read "
    "files but cannot change anything, and it has none of your context. Its benefit is that its investigative "
    "work does not have to stay in your own context. What it reports is information for you to weigh; the "
    "decisions stay yours."
)
HELPER = (
    "You are a helper answering one well-defined question for another agent that is working on a larger "
    "task. You can list and read files in the working directory; you cannot change anything. That agent sees "
    "only your final message, so make it a complete, factual answer: what you found, exact values and file "
    "names, and what you could not establish."
)
REVIEWER = (
    "You are reviewing another agent's work with a clean context. You are shown only what it changed in the "
    "working directory, as a diff, and the final answer it gave, not the request it was working from or how "
    "it got there. Reason backward from the work itself, and rediscover whatever context you need by reading "
    "the files in the working directory; you can list and read files but cannot change anything. Look for "
    "bugs such as logic errors and missing edge cases, and feel free to question choices in the work that the "
    "original agent may have overlooked, including ones it may have been told to make. Report each one with "
    "the evidence for it; if you find none, return an empty list of findings."
)
FILTER = (
    "A separate review agent has looked at your work. It saw only the diff of your file changes and your "
    "final answer: not the task, not your reasoning, not the decisions you made along the way. Use your "
    "broader context of the task's instructions and your decisions to filter its findings. Keep a finding "
    "only if it is a real problem within the scope of the task; reject findings that are mistaken, already "
    "handled, would go against what the task asks, or would mean doing work outside its scope. Do not change "
    "anything yet.\n\n# Findings\n"
)
FIX = (
    "Now fix the findings you kept and leave the rest as they are. Then give the complete final answer again "
    "in exactly the format the task asks for, with no commentary on the review."
)
REVIEW = obj(findings=ARR(obj(problem=STR, evidence=STR)))
DECISIONS = obj(decisions=ARR(obj(finding=STR, keep=BOOL,reason=STR)))
READ_ONLY = ("list_files", "read_file")
MAX_HELPERS = 8  # safety cap; the sources give no number
MAX_ROUNDS = 3  # safety cap; the sources loop "through multiple code-review cycles" with no stated limit
DIFF_LIMIT = 20_000  # same as the harness's tool output limit


def _diff(ws, base: dict) -> str:
    """Unified diff of the workspace against the snapshot taken before the writer started."""
    now = ws.snapshot()
    parts = []
    for f in sorted(set(base) | set(now)):
        a, b = base.get(f), now.get(f)
        if a == b:
            continue
        parts.append("".join(difflib.unified_diff(
            (a or "").splitlines(keepends=True), (b or "").splitlines(keepends=True),
            fromfile=f"a/{f}" if a is not None else "/dev/null", tofile=f"b/{f}" if b is not None else "/dev/null",
        )))
    text = "\n".join(parts) or "(no file changes)"
    return text if len(text) <= DIFF_LIMIT else text[:DIFF_LIMIT] + f"\n[truncated {len(text) - DIFF_LIMIT} chars]"


def _investigate_tool(ctx, read_only):
    counter = itertools.count(1)
    one_at_a_time = threading.Lock()  # source A: parallel subagents "might give conflicting responses"

    def run(args: dict) -> str:
        with one_at_a_time:
            n = next(counter)
            if n > MAX_HELPERS:
                return "No helpers left for this task. Look into it yourself."
            return ctx.agent(f"helper-{n}", HELPER, tools=read_only, tier="worker").run(args["question"])

    return Tool(
        "investigate",
        "Ask a new helper agent a well-defined question about the working directory. It can list and read "
        "files but cannot change anything, and it has none of your context, so include everything it needs "
        "to know. Returns its answer. Helpers run one at a time.",
        obj(question=STR),
        run,
    )


def run(task, ctx):
    # Single-writer invariant: only the writer gets tools that can change the graded workspace.
    read_only = [t for t in ctx.tools() if t.name in READ_ONLY]
    base = ctx.workspace.snapshot()
    writer = ctx.agent("writer", WRITER, tools=ctx.tools() + [_investigate_tool(ctx, read_only)])
    answer = writer.run(task)
    for rnd in range(1, MAX_ROUNDS + 1):
        reviewer = ctx.agent(f"reviewer-{rnd}", REVIEWER, tools=read_only, tier="worker")  # fresh, clean context
        findings = reviewer.ask_json(
            f"# Diff of the work\n{_diff(ctx.workspace, base)}\n\n# Final answer given\n{answer}", REVIEW,
        ).get("findings") or []
        if not findings:
            break
        listed = "\n".join(
            f"{i}. {f.get('problem', '')}\n   Evidence: {f.get('evidence', '')}" for i, f in enumerate(findings, 1)
        )
        decisions = writer.ask_json(FILTER + listed, DECISIONS).get("decisions") or []
        if not any(d.get("keep") for d in decisions):
            break  # nothing kept: stop rather than loop on rejected findings
        answer = writer.send(FIX) or answer  # benchmark adapter: the writer restates the final answer
    return answer
