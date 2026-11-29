"""Relay across time: an initializer writes a checklist, then fresh sessions each do one item and update a progress file.

    [initializer] -> RELAY.md checklist -> loop: [fresh session] orient from RELAY.md, do ONE item, verify, record
         -> [final session] -> answer

Strictly serial; the only memory between sessions is the files in the working directory.
Sources: Anthropic, "Effective harnesses for long-running agents"; G. Huntley's "Ralph" loop.
"""
CATEGORY = "swarm"
from swarmbench import ARR, BOOL, INT, STR, obj
from swarmbench.helpers import SOLVER

INITIALIZER = (
    "You set up a task for a relay of agents who will each work in a fresh session with no memory. "
    "Inspect the task and the working directory, then write a checklist of small, concrete, verifiable "
    "items that together complete the task, in the order they should be done. Do not do the work."
)
SESSION = (
    "You are one session in a relay of agents working on a task. You have no memory of earlier sessions; "
    "RELAY.md in the working directory records the checklist and what earlier sessions did. Read it, "
    "check the current state of the files, then do exactly one unfinished item and verify it. If an item "
    "marked done is actually broken, fix that instead. Leave the work in a clean state for the next session."
)
MAX_SESSIONS = 8
RESULT = obj(notes=STR, item_done=INT, everything_done=BOOL)


def _write(ctx, items, done, notes):
    lines = ["# Relay progress", "", "## Checklist"]
    lines += [f"- [{'x' if i in done else ' '}] {i}: {item}" for i, item in enumerate(items)]
    lines += ["", "## Session notes"] + (notes or ["(none yet)"])
    ctx.workspace.write("RELAY.md", "\n".join(lines) + "\n")


def run(task, ctx):
    items = ctx.agent("initializer", INITIALIZER).ask_json(f"# Task\n{task}", obj(items=ARR(STR))).get("items", [])
    done, notes = set(), []
    for n in range(1, MAX_SESSIONS + 1):
        if len(done) >= len(items):
            break
        _write(ctx, items, done, notes)
        r = ctx.agent(f"session-{n}", SESSION).ask_json(
            f"# Task\n{task}\n\nReport the checklist number you completed (-1 if none), notes for later sessions, "
            "and whether the whole task is now finished and verified.", RESULT
        )
        if isinstance(r.get("item_done"), int) and 0 <= r["item_done"] < len(items):
            done.add(r["item_done"])
        notes.append(f"- Session {n}: {r.get('notes', '')}")
        if r.get("everything_done"):
            break
    _write(ctx, items, done, notes)
    return ctx.agent("final-session", SOLVER).run(
        f"{task}\n\nEarlier sessions worked on this; RELAY.md records what they did. Verify the result, fix "
        "anything wrong or missing, and give the final answer."
    )
