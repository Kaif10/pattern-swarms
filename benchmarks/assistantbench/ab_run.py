"""AssistantBench (dev set) with the single agent or Magentic-One, every agent step a headless Claude
Code session (`claude -p`), all on one model.

  uv run python benchmarks/assistantbench/ab_run.py <arch> <dev.jsonl> <out_dir> <model> [parallel]
  arch: single_agent | dual_ledger

single_agent: Claude Code's default agent with WebSearch, WebFetch and Bash (to run Python).
dual_ledger:  Magentic-One. Orchestrator prompts, Task Ledger / Progress Ledger loop, stall counter,
              re-planning, limits, Coder / FileSurfer / ComputerTerminal behaviour: all imported unchanged
              from patterns/dual_ledger/pattern.py (Microsoft's open-source prompts). Added back: the
              WebSurfer (left out of the offline version), using Magentic-One's WebSurfer description
              minus the browser interactions this harness cannot do (clicking, scrolling, typing into forms).
              It browses with WebSearch and WebFetch. Deviation: no real Chromium browser or screenshots.
The questions' answers are never given to the agents; the gold answers stay in the jsonl, read only by
the scorer (ab_score.py) after solving.
"""
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "patterns", "dual_ledger"))
sys.path.insert(0, os.path.join(ROOT, "src"))
import pattern as M  # noqa: E402  (patterns/dual_ledger/pattern.py)

# Same instruction for both architectures: what form the answer must take (AssistantBench answers are a
# number, a short string, a list of strings one per line, or JSON dicts).
ANSWER_FORMAT = ("Answer with only the final answer, with no explanation: a number (digits only, no units), "
                 "a short string, or, if the question asks for several items, one item per line. "
                 "If you cannot find the answer, give your best guess.")

WEB_SURFER = "WebSurfer"
WEB_SURFER_DESC = ("A helpful assistant with access to the web. Ask them to perform web searches and open pages. "
                   "It can also summarize the entire page, or answer questions based on the content of the page.")
WEB_SURFER_SYSTEM = M.FILE_SURFER_SYSTEM  # Magentic-One's surfers use the same generic assistant system message
DESCRIPTIONS = {WEB_SURFER: WEB_SURFER_DESC, **M.DESCRIPTIONS}  # WebSurfer first, as in Magentic-One's team
NAMES = list(DESCRIPTIONS)
TEAM = "\n".join(f"{n}: {d}" for n, d in DESCRIPTIONS.items())


def claude(prompt, model, system=None, tools="", cwd=None, timeout=1800):
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--strict-mcp-config",
           "--setting-sources", "", "--dangerously-skip-permissions", "--tools", tools]
    tmp = None
    if system is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
        tmp.write(system)
        tmp.close()
        cmd += ["--system-prompt-file", tmp.name]
    env = dict(os.environ, ANTHROPIC_DEFAULT_HAIKU_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model,
               CLAUDE_CODE_SUBAGENT_MODEL=model)
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           cwd=cwd, env=env, timeout=timeout)
        d = json.loads(p.stdout)
    except Exception as e:  # noqa: BLE001
        d = {"result": f"(error: {e!r})"[:300], "modelUsage": {}}
    finally:
        if tmp:
            os.unlink(tmp.name)
    return d.get("result") or "", d.get("modelUsage", {}), d.get("total_cost_usd") or 0


class Run:
    def __init__(self, model, cwd):
        self.model, self.cwd, self.usage, self.cost, self.calls = model, cwd, {}, 0.0, 0

    def call(self, prompt, system=None, tools=""):
        text, usage, cost = claude(prompt, self.model, system, tools, self.cwd)
        self.calls += 1
        self.cost += cost
        for m, u in usage.items():
            agg = self.usage.setdefault(m, {"outputTokens": 0, "webSearchRequests": 0})
            agg["outputTokens"] += u.get("outputTokens", 0)
            agg["webSearchRequests"] += u.get("webSearchRequests", 0)
        return text


def single_agent(task, run):
    return run.call(f"{task}\n\n{ANSWER_FORMAT}", tools="WebSearch,WebFetch,Bash")


def run_python(code, cwd):
    f = os.path.join(cwd, "_terminal.py")
    open(f, "w", encoding="utf-8").write(code)
    try:
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, cwd=cwd, timeout=120)
        return f"exit code {p.returncode}\n--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}"
    except subprocess.TimeoutExpired:
        return "Timeout: the script ran for more than 120 seconds."


def terminal(thread, cwd):
    """M._terminal's logic (Magentic-One's Executor), running Python locally."""
    checked = 0
    for src, text in reversed(thread):
        if src == M.TERMINAL:
            continue
        m = M.CODE_BLOCK.search(text)
        if m:
            lang, code = m.group(1).lower(), m.group(2)
            if lang not in ("python", "py"):
                return f"Only Python code blocks can be run here; the latest code block is marked '{lang}'."
            out = run_python(code, cwd)
            hit = re.match(r"exit code (-?\d+)\n--- stdout ---\n(.*)\n--- stderr ---\n(.*)\Z", out, re.DOTALL)
            if not hit:
                return out
            rc, output = hit.group(1), (hit.group(2) + hit.group(3)).strip()
            if not output:
                return (f"The script ran but produced no output to console. The Unix exit code was: {rc}. "
                        "If you were expecting output, consider revising the script to ensure content is printed to stdout.")
            return f"The script ran, then exited with Unix exit code: {rc}\nIts output was:\n{output[:8000]}"
        checked += 1
        if checked >= M.TERMINAL_LOOKBACK:
            break
    return M.NO_CODE


def parse_ledger(text):
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        p = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}
    ok = all(isinstance(p.get(k), dict) and "answer" in p[k] for k in
             ("is_request_satisfied", "is_in_loop", "is_progress_being_made", "next_speaker", "instruction_or_question"))
    if not ok or not (p["is_request_satisfied"]["answer"] is True or p["next_speaker"]["answer"] in NAMES):
        return {}
    return p


def magentic_one(task, run):
    """M.run's control flow, with the WebSurfer added to the team."""
    render = M._render
    orch = M.ORCHESTRATOR_SYSTEM
    facts = run.call(M.FACTS_PROMPT.format(task=task), orch)
    plan = run.call(f"[user]\n{M.FACTS_PROMPT.format(task=task)}\n\n[assistant]\n{facts}\n\n[user]\n{M.PLAN_PROMPT.format(team=TEAM)}", orch)
    thread = [("Orchestrator", M.TASK_LEDGER.format(task=task, team=TEAM, facts=facts, plan=plan))]
    stalls, replans, rounds, trace = 0, 0, 0, []
    for step in range(M.MAX_ROUNDS + M.MAX_REPLANS + 2):
        if rounds >= M.MAX_ROUNDS:
            break
        prompt = render(thread) + "\n\n" + M.PROGRESS_PROMPT.format(task=task, team=TEAM, names=", ".join(NAMES))
        p = {}
        for _ in range(3):  # pattern.py allows 10 JSON retries; 3 here (each retry is a full session)
            p = parse_ledger(run.call(prompt, orch))
            if p:
                break
        if not p:
            trace.append("ledger did not parse")
            break
        if p["is_request_satisfied"]["answer"] is True:
            trace.append("satisfied")
            break
        if p["is_in_loop"]["answer"] is True or p["is_progress_being_made"]["answer"] is not True:
            stalls += 1
            if stalls > M.MAX_STALLS:
                stalls, replans = 0, replans + 1
                trace.append(f"replan {replans}")
                if replans > M.MAX_REPLANS:
                    break
                fp = render(thread) + "\n\n" + M.FACTS_UPDATE_PROMPT.format(task=task, facts=facts)
                facts = run.call(fp, orch)
                plan = run.call(f"[user]\n{fp}\n\n[assistant]\n{facts}\n\n[user]\n{M.PLAN_UPDATE_PROMPT.format(team=TEAM)}", orch)
                thread = [("Orchestrator", M.TASK_LEDGER.format(task=task, team=TEAM, facts=facts, plan=plan))]
                continue
        speaker = p["next_speaker"]["answer"]
        thread.append(("Orchestrator", p["instruction_or_question"]["answer"]))
        rounds += 1
        trace.append(speaker)
        speak = M.SPEAK.format(name=speaker, thread=render(thread))
        if speaker == WEB_SURFER:
            reply = run.call(speak, WEB_SURFER_SYSTEM, tools="WebSearch,WebFetch")
        elif speaker == M.FILE_SURFER:
            reply = run.call(speak, M.FILE_SURFER_SYSTEM, tools="Read,Glob")
        elif speaker == M.CODER:
            reply = run.call(speak, M.CODER_SYSTEM)
        else:
            reply = terminal(thread, run.cwd)
        thread.append((speaker, (reply or "(no reply)")[:20000]))
    final = run.call(render(thread) + "\n\n" + M.FINAL_ANSWER_PROMPT.format(task=task) + M.FINAL_FORMAT + "\n" + ANSWER_FORMAT, orch)
    return final, trace


def run_one(arch, q, out_dir, model):
    out = os.path.join(out_dir, f"{q['id'][:12]}.json")
    if os.path.exists(out):
        return q["id"][:12], "cached"
    cwd = os.path.join(out_dir, "cwd", q["id"][:12])  # empty working folder
    os.makedirs(cwd, exist_ok=True)
    run = Run(model, cwd)
    trace = []
    if arch == "single_agent":
        answer = single_agent(q["task"], run)
    else:
        answer, trace = magentic_one(q["task"], run)
    d = {"id": q["id"], "arch": arch, "model": model, "answer": answer, "trace": trace,
         "calls": run.calls, "cost_usd": run.cost, "modelUsage": run.usage}
    json.dump(d, open(out, "w", encoding="utf-8"), indent=1)
    return q["id"][:12], f"{run.calls} calls"


def main():
    arch, dev, out_dir, model = sys.argv[1:5]
    par = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    qs = [json.loads(line) for line in open(dev, encoding="utf-8") if line.strip()]
    qs = [{"id": q["id"], "task": q["task"]} for q in qs]  # drop answers before anything else
    if len(sys.argv) > 6:
        qs = qs[: int(sys.argv[6])]
    os.makedirs(out_dir, exist_ok=True)
    with cf.ThreadPoolExecutor(par) as ex:
        for qid, st in ex.map(lambda q: run_one(arch, q, out_dir, model), qs):
            print(arch, qid, st, flush=True)


if __name__ == "__main__":
    main()
