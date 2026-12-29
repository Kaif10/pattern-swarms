"""AssistantBench (dev set), and BrowseComp questions for the swarm and Magentic-One, with every agent step a
headless Claude Code session (`claude -p`), all on one model.

  uv run python benchmarks/assistantbench/ab_run.py <arch> <questions> <out_dir> <model> [parallel] [limit]
  arch: single_agent | single_agent_research_prompt | orchestrator_workers | swarm_handoff | dual_ledger
  questions: AssistantBench dev.jsonl, or bc_questions.json from benchmarks/browsecomp/bc_prep.py

single_agent: Claude Code's default agent with WebSearch, WebFetch and Bash (to run Python).
              (The published BrowseComp single-agent cell was run with bc_run.py: WebSearch and WebFetch only.)
orchestrator_workers: Anthropic's research system, same configuration as bc_run.py.
swarm_handoff: OpenAI Agents SDK research-agent example (see swarm_research below).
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


def claude(prompt, model, system=None, tools="", cwd=None, timeout=1800, schema=None, log=None):
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--strict-mcp-config",
           "--setting-sources", "", "--dangerously-skip-permissions", "--tools", tools]
    if schema:
        cmd += ["--json-schema", schema]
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
    if log is not None:
        log.append({k: d.get(k) for k in ("session_id", "num_turns", "terminal_reason", "duration_ms")})
    text = d.get("result") or ""
    if d.get("is_error") or not text and d.get("structured_output") is None:
        text = f"(error: {text[:200]})"
    if schema and d.get("structured_output") is not None:
        text = json.dumps(d["structured_output"])
    return text, d.get("modelUsage", {}), d.get("total_cost_usd") or 0


class Run:
    def __init__(self, model, cwd):
        self.model, self.cwd, self.usage, self.cost, self.calls = model, cwd, {}, 0.0, 0
        self.sessions = []  # session id and subagent statistics, kept so runs can be audited
        self.failed_calls = 0  # calls refused by a usage limit or that crashed: such a run is invalid

    def call(self, prompt, system=None, tools="", schema=None):
        text, usage, cost = claude(prompt, self.model, system, tools, self.cwd, schema=schema, log=self.sessions)
        self.calls += 1
        self.cost += cost
        if text.startswith("(error:") or "hit your" in text[:80]:
            self.failed_calls += 1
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


def magentic_one(task, run, fmt=ANSWER_FORMAT):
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
    final = run.call(render(thread) + "\n\n" + M.FINAL_ANSWER_PROMPT.format(task=task) + M.FINAL_FORMAT + ("\n" + fmt if fmt else ""), orch)
    return final, trace


# ---- Anthropic's research system (same configuration as benchmarks/browsecomp/bc_run.py) ----
BC_DIR = os.path.join(ROOT, "benchmarks", "browsecomp")
sys.path.insert(0, BC_DIR)
import bc_run  # noqa: E402
PROMPTS_DIR = os.environ.get("RESEARCH_PROMPTS_DIR", "")  # folder holding the cookbook prompts


def orchestrator_workers(prompt, run):
    """One headless session: lead with Anthropic's cookbook lead prompt, research_subagent subagents."""
    cmd = bc_run.build_cmd("orchestrator_workers", run.model, PROMPTS_DIR)
    env = dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL=run.model, ANTHROPIC_DEFAULT_HAIKU_MODEL=run.model,
               ANTHROPIC_SMALL_FAST_MODEL=run.model, **bc_run.FOREGROUND)
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=run.cwd,
                           env=env, timeout=3600)
        d = json.loads(p.stdout)
    except Exception as e:  # noqa: BLE001
        d = {"result": f"(error: {e!r})"[:300], "modelUsage": {}}
    text = d.get("result") or ""
    run.sessions.append({k: d.get(k) for k in ("session_id", "subagent_stats", "num_turns", "terminal_reason", "duration_ms")})
    problem = "is_error" if d.get("is_error") or not text else bc_run.subagent_problem(d)
    if problem:
        text = f"(error: {problem}) {text[:200]}"
    run.calls += 1
    run.cost += d.get("total_cost_usd") or 0
    if text.startswith("(error:") or "hit your" in text[:80]:
        run.failed_calls += 1
    for m, u in d.get("modelUsage", {}).items():
        agg = run.usage.setdefault(m, {"outputTokens": 0, "webSearchRequests": 0})
        agg["outputTokens"] += u.get("outputTokens", 0)
        agg["webSearchRequests"] += u.get("webSearchRequests", 0)
    return text


# ---- OpenAI swarm, research configuration (patterns/swarm_handoff/pattern.py, web variant as in
#      workflows/tau_bench_architectures.js swarmHandoff): Research, Planning and Report writing agents share one
#      conversation; the active agent may transfer it; the agent that replies without transferring answers. ----
SH_AGENTS = {
    "Research agent": ("You are the research agent. Plan how to tackle the task and use your tools to take actions and "
                       "acquire data: search and read the web, and run code to do data analysis.",
                       "Uses tools to take actions and acquire data: web search and retrieval, and code execution to do data analysis."),
    "Planning agent": ("You are the planning agent, a specialist that is great at planning. Excel at that one task rather "
                       "than trying to be good at everything.", "A specialist that is great at planning."),
    "Report writing agent": ("You are the report writing agent, a specialist that is great at report writing. Excel at "
                             "that one task rather than trying to be good at everything.", "A specialist that is great at report writing."),
}
SH_TOOLS = {"Research agent": "WebSearch,WebFetch,Bash", "Planning agent": "", "Report writing agent": ""}
SH_MAX_HANDOFFS = 8


def sh_fn(name):
    return "transfer_to_" + name.lower().replace(" ", "_")


SH_SYSTEM = ("You are part of a multi-agent system. An agent has instructions and tools and can hand off the conversation "
             "to another agent when appropriate. Handoffs are made by calling a handoff function named "
             "transfer_to_<agent_name>; the receiving agent takes over the conversation and sees the entire conversation "
             "so far. Transfers are handled in the background; do not mention or draw attention to them in your reply. "
             "If you reply without calling a handoff function, your reply goes directly to the user and ends the work, so "
             "it must give the final answer in exactly the format the task asks for.\n\n")
SH_TURN = ("# Your handoff functions\n" + "\n".join(f"- {sh_fn(n)}: Handoff to the {n} agent to handle the request. {d}"
                                                  for n, (_, d) in SH_AGENTS.items()) +
           "\n\n# How to respond\nYou may use your own tools during this turn. End the turn by returning an object:\n"
           "- action \"transfer\" with transfer_to set to one handoff function name: calls that handoff function. `message` is your message in the conversation before the call (may be empty).\n"
           "- action \"reply\" with transfer_to \"\": `message` is your reply.\n"
           "Your own tool calls and their results are not kept in the conversation, only your message, so include in your message what you found or did that the conversation needs.")
SH_SCHEMA = json.dumps({"type": "object", "properties": {"action": {"type": "string", "enum": ["transfer", "reply"]},
                        "transfer_to": {"type": "string", "enum": [""] + [sh_fn(n) for n in SH_AGENTS]},
                        "message": {"type": "string"}}, "required": ["action", "transfer_to", "message"]})


def swarm_research(task, run):
    names = list(SH_AGENTS)
    fn2name = {sh_fn(n): n for n in names}
    msgs, active, hop, last, trace = [("user", task)], names[0], 0, "", []
    for _ in range(2 * (SH_MAX_HANDOFFS + 1)):
        convo = "\n\n".join(f"[{w}]\n{t}" for w, t in msgs)
        out = run.call(f"# Conversation so far\n{convo}\n\n{SH_TURN}", SH_SYSTEM + SH_AGENTS[active][0],
                       tools=SH_TOOLS[active], schema=SH_SCHEMA)
        try:
            r = json.loads(out)
        except (json.JSONDecodeError, TypeError):
            r = {"action": "reply", "transfer_to": "", "message": out}
        msg = r.get("message") or ""
        target = fn2name.get(r.get("transfer_to") or "")
        if r.get("action") != "transfer" or not target:
            trace.append(f"{active} replied")
            return msg, trace
        last = msg or last
        if msg:
            msgs.append((active, msg))
        if target == active:
            res = f"You are already the {target}."
        elif hop >= SH_MAX_HANDOFFS:
            res = "Handoffs are no longer available. Answer the request yourself."
        else:
            res = json.dumps({"assistant": target})
        msgs.append((f"{active} called {sh_fn(target)}", res))
        if target != active and hop < SH_MAX_HANDOFFS:
            trace.append(f"{active} -> {target}")
            active, hop = target, hop + 1
    return last, trace


def run_one(arch, q, out_dir, model):
    out = os.path.join(out_dir, f"{q['id'][:12]}.json")
    if os.path.exists(out):
        return q["id"][:12], "cached"
    cwd = os.path.join(out_dir, "cwd", q["id"][:12])  # empty working folder
    os.makedirs(cwd, exist_ok=True)
    run = Run(model, cwd)
    trace = []
    browsecomp = "problem" in q
    task = bc_run.QUERY_TEMPLATE.format(Question=q["problem"]) if browsecomp else q["task"]
    fmt = "" if browsecomp else ANSWER_FORMAT  # BrowseComp's template already prescribes the answer format
    full = task + ("\n\n" + fmt if fmt else "")
    if arch == "single_agent":
        answer = run.call(full, tools="WebSearch,WebFetch,Bash") if browsecomp else single_agent(q["task"], run)
    elif arch == "single_agent_research_prompt":
        # Control for the swarm result: one agent with the swarm's Research-agent instructions and tools, and no
        # handoffs or multi-agent framing. The swarm never handed off, so this isolates its prompt from its structure.
        answer = run.call(full, SH_AGENTS["Research agent"][0], tools=SH_TOOLS["Research agent"])
    elif arch == "dual_ledger":
        answer, trace = magentic_one(task, run, fmt)
    elif arch == "orchestrator_workers":
        answer = orchestrator_workers(full, run)
    elif arch == "swarm_handoff":
        answer, trace = swarm_research(full, run)
    else:
        raise SystemExit(f"unknown arch {arch}")
    d = {"id": q["id"], "arch": arch, "model": model, "answer": answer, "result": answer, "trace": trace,
         "calls": run.calls, "failed_calls": run.failed_calls, "cost_usd": run.cost, "modelUsage": run.usage,
         "sessions": run.sessions}
    if run.failed_calls:  # usage limit or harness error: keep it out of the results, stop the queue
        os.makedirs(out_dir + "_failed", exist_ok=True)
        json.dump(d, open(os.path.join(out_dir + "_failed", os.path.basename(out)), "w", encoding="utf-8"), indent=1)
        raise SystemExit(f"{q['id'][:12]}: {run.failed_calls} failed calls; stopping so nothing invalid is recorded")
    json.dump(d, open(out + ".tmp", "w", encoding="utf-8"), indent=1)
    os.replace(out + ".tmp", out)
    return q["id"][:12], f"{run.calls} calls"


def main():
    arch, dev, out_dir, model = sys.argv[1:5]
    par = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    if dev.endswith(".json"):  # BrowseComp questions file from bc_prep.py: [{"id", "problem"}], no answers
        qs = [{"id": q["id"], "problem": q["problem"]} for q in json.load(open(dev, encoding="utf-8"))]
    else:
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
