"""Magentic-One (dual_ledger) on tau-bench retail, driven from Python with headless Claude Code sessions.

  uv run python benchmarks/tau_bench/tau_m1.py <sessions_base> <model> <user_model> <tasks e.g. 0-19> [parallel]

Each customer turn, Magentic-One (patterns/dual_ledger/pattern.py: Orchestrator prompts, Task/Progress Ledger loop,
stall counter, re-planning; team FileSurfer, Coder, ComputerTerminal, no WebSurfer since there is no web) gets the
same turn prompt the other architectures get. The team acts on the store the Magentic-One way: the Coder writes
Python that runs tau-bench's tools through tau_session.py, and the ComputerTerminal executes it. The Orchestrator's
final answer is the store's message to the customer; this driver sends it with `tau_session.py respond`.
The simulated customer is tau-bench's own user prompt (tau_user.py), as for every other architecture.
Scoring: tau_session.py reward (tau-bench's Env.calculate_reward), afterwards.
"""
import concurrent.futures as cf
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "benchmarks", "assistantbench"))
import ab_run  # noqa: E402
M = ab_run.M
# Magentic-One's team without the WebSurfer (pattern.py's team): there is no web in tau-bench.
ab_run.NAMES, ab_run.TEAM = M.NAMES, M.TEAM

TAUBR = os.environ.get("TAUBR", r"D:\bench\tau")
PY = sys.executable
TAU_PYTHON = os.environ.get("TAU_PYTHON", os.path.join(ROOT, ".venv", "Scripts", "python.exe"))
os.environ["PYDANTIC_DISABLE_PLUGINS"] = "__all__"
MAX_TURNS = 15


def sh(*args):
    p = subprocess.run([PY, os.path.join(TAUBR, "tau_session.py"), *args], capture_output=True, text=True,
                       encoding="utf-8")
    return p.stdout.strip()


def render(tr):
    return "\n\n".join(f"{w}: {t}" for w, t in tr)


def turn_task(session, tr):
    ts = os.path.join(TAUBR, "tau_session.py").replace("\\", "/")
    # the exact interpreter that has tau-bench's dependencies; a bare "python" launched from the terminal's code can
    # resolve to a base interpreter without them on Windows
    py = TAU_PYTHON.replace("\\", "/")
    s = session.replace("\\", "/")
    return (f"You are the customer-service side of an online retail store, in a conversation with a customer. "
            f"The store policy and tools are available only through this command-line program, run from Python "
            f"(subprocess) or a shell:\n"
            f"  policy: \"{py}\" \"{ts}\" wiki\n  tool list: \"{py}\" \"{ts}\" tools\n"
            f"  call a tool: \"{py}\" \"{ts}\" call \"{s}\" <tool_name> '<json arguments>'\n"
            f"  tool calls made so far: \"{py}\" \"{ts}\" log \"{s}\"\n"
            f"Follow the policy exactly. Do not read or search any other files.\n\n"
            f"The conversation so far (User = the customer, Agent = the store):\n\n{render(tr)}\n\n"
            f"Your job now: take whatever actions this turn needs, then give the store's next single message to the "
            f"customer. The final answer must be exactly that message and nothing else.")


def user_turn(task, tr, user_model, cwd):
    up = subprocess.run([PY, os.path.join(TAUBR, "tau_user.py"), "user_prompt", str(task)], capture_output=True,
                        text=True, encoding="utf-8").stdout
    prompt = (f"{up}\n\nThe conversation so far (Agent = the customer-service agent, User = you):\n\n{render(tr)}\n\n"
              f"Reply with only your next single message as the user (or ###STOP### alone if your goal is satisfied).")
    text, _, _ = ab_run.claude(prompt, user_model, tools="", cwd=cwd)
    return text.strip()


def dialog(base, task, model, user_model):
    session = os.path.join(base, "dual_ledger", f"t{task}")
    out = os.path.join(base, "dual_ledger", f"t{task}.result.json")
    if os.path.exists(out):
        return json.load(open(out, encoding="utf-8"))
    sh("init", session, str(task))
    cwd = os.path.join(session, "cwd")
    os.makedirs(cwd, exist_ok=True)
    run = ab_run.Run(model, cwd)
    tr, ended, traces = [("Agent", "Hi! How can I help you today?")], "turn_cap", []
    for turn in range(1, MAX_TURNS + 1):
        u = user_turn(task, tr, user_model, cwd)
        tr.append(("User", u))
        if "###STOP###" in u:
            ended = "stop"
            break
        answer, trace = ab_run.magentic_one(turn_task(session, tr), run, fmt="")
        traces.append(trace)
        meta = json.load(open(os.path.join(session, "meta.json"), encoding="utf-8"))
        if not meta.get("done"):
            sh("respond", session, answer)
        tr.append(("Agent", answer))
        if meta.get("done"):  # transfer_to_human_agents was called
            ended = "transfer"
            break
    res = {"arch": "dual_ledger", "task": task, "ended": ended, "turns": turn, "calls": run.calls,
           "failed_calls": run.failed_calls, "cost_usd": run.cost, "traces": traces, "modelUsage": run.usage}
    if run.failed_calls:  # usage limit or harness error: set the session aside, stop the queue
        import shutil
        bad = os.path.join(base, "dual_ledger_failed")
        os.makedirs(bad, exist_ok=True)
        json.dump(res, open(os.path.join(bad, f"t{task}.result.json"), "w", encoding="utf-8"), indent=1)
        shutil.move(session, os.path.join(bad, f"t{task}_{os.getpid()}"))
        raise SystemExit(f"t{task}: {run.failed_calls} failed calls; stopping so nothing invalid is recorded")
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    return res


def main():
    base, model, user_model, rng = sys.argv[1:5]
    par = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    a, b = (int(x) for x in rng.split("-"))
    with cf.ThreadPoolExecutor(par) as ex:
        for r in ex.map(lambda t: dialog(base, t, model, user_model), range(a, b + 1)):
            print(r["task"], r["ended"], r["turns"], r["calls"], r["failed_calls"], flush=True)


if __name__ == "__main__":
    main()
