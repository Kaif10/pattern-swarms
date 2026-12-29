"""Run BrowseComp questions with the single agent or Anthropic's research system, one headless
Claude Code session per question (so each question has its own web-search allowance).

  python bc_run.py <arch> <questions.json> <out_dir> <model or lead+subagent models> [parallel]
  arch: single_agent | orchestrator_workers

single_agent:         Claude Code's default agent with WebSearch and WebFetch only.
orchestrator_workers: Anthropic's multi-agent research system with its published cookbook prompts,
                      verbatim (research_lead_agent.md as the lead's system prompt,
                      research_subagent.md as the subagents' prompt). The lead's tools: the Agent tool
                      (subagents only of type research_subagent), WebSearch, WebFetch. Subagents: WebSearch,
                      WebFetch. Every agent uses the same model. The tool names in the prompts are mapped in
                      one appended note (run_blocking_subagent -> Agent tool, complete_task -> final reply,
                      web_search/web_fetch -> WebSearch/WebFetch). The CitationAgent pass is not run
                      (it only adds citations; it does not change the answer).
Prompt: simple-evals' BrowseComp QUERY_TEMPLATE, verbatim. Answers are never on disk while solving.
"""
import concurrent.futures as cf
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
QUERY_TEMPLATE = """
{Question}

Your response should be in the following format:
Explanation: {{your explanation for your final answer}}
Exact Answer: {{your succinct, final answer}}
Confidence: {{your confidence score between 0% and 100% for your answer}}
""".strip()

TOOL_NOTE = """

<tool_mapping>
In this environment the tools named above are provided as follows: `run_blocking_subagent` is the Agent tool with subagent_type "research_subagent" (put the subagent's instructions in its prompt; several Agent calls in one message run in parallel); `web_search` and `web_fetch` are the WebSearch and WebFetch tools; `complete_task` means writing your final reply. There are no Google Suite or other internal tools.
</tool_mapping>"""
SUB_NOTE = """

<tool_mapping>
In this environment `web_search` and `web_fetch` are the WebSearch and WebFetch tools, and `complete_task` means writing your final reply, which is returned to the lead researcher. There are no Google Suite, repl or other internal tools.
</tool_mapping>"""


# Claude Code's own helper agents. They don't have Anthropic's subagent prompt, so the lead may not start them. While
# "web-fetch" is allowed, Claude Code also takes the WebFetch tool away from the lead.
BUILT_IN_AGENTS = ("general-purpose", "Explore", "Plan", "claude", "claude-code-guide", "statusline-setup", "web-fetch", "fork")


def subagent_problem(d):
    """Why a finished lead session is not a valid run of the design, or None."""
    s = d.get("subagent_stats")
    if s is None:
        return "no subagent statistics recorded"
    if s.get("started_in_background"):
        return "subagents ran in the background, so the lead did not wait for them"
    if sum((s.get("killed") or {}).values()) or s.get("failed"):
        return f"subagents cut off or failed: {s.get('killed')}, failed {s.get('failed')}"
    if s.get("completed", 0) < s.get("spawned", 0):
        return f"only {s.get('completed')} of {s.get('spawned')} subagents finished"
    other = set(s.get("by_type") or {}) - {"research_subagent"}
    return f"built-in helpers used: {sorted(other)}" if other else None


# Anthropic's lead waits for its subagents. Without this, Claude Code starts them in the background and, in headless
# mode, cuts off any still running 10 minutes after the lead's last turn (the second setting: no such limit).
FOREGROUND = {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "0"}


def date_str():
    return datetime.date.today().strftime("%B %d, %Y")


def build_cmd(arch, model, workdir, sub_model=None):
    base = ["claude", "-p", "--model", model, "--output-format", "json", "--strict-mcp-config",
            "--setting-sources", "", "--dangerously-skip-permissions"]
    if arch == "single_agent":
        return base + ["--tools", "WebSearch,WebFetch"]
    lead = open(os.path.join(workdir, "research_lead_agent.md"), encoding="utf-8").read()
    sub = open(os.path.join(workdir, "research_subagent.md"), encoding="utf-8").read()
    lead = lead.replace("{{.CurrentDate}}", date_str()) + TOOL_NOTE
    sub = sub.replace("{{.CurrentDate}}", date_str()) + SUB_NOTE
    os.makedirs(os.path.join(workdir, "prompts"), exist_ok=True)
    lead_f, agents_f = os.path.join(workdir, "prompts", "lead.md"), os.path.join(workdir, "prompts", "agents.json")
    open(lead_f, "w", encoding="utf-8").write(lead)
    agents = {"research_subagent": {
        "description": "A research subagent that carries out one research task given by the lead researcher and returns a dense report.",
        "prompt": sub, "tools": ["WebSearch", "WebFetch"], "model": sub_model or model}}
    json.dump(agents, open(agents_f, "w", encoding="utf-8"))
    return base + ["--tools", "Agent,WebSearch,WebFetch", "--system-prompt-file", lead_f, "--agents", agents_f,
                   "--disallowedTools", ",".join(f"Agent({a})" for a in BUILT_IN_AGENTS)]


def run_one(arch, q, out_dir, model, workdir):
    # model may be "<lead>+<subagents>" (e.g. claude-sonnet-4-6+claude-haiku-4-5): Anthropic's published setup
    # used a stronger lead than its subagents (Opus 4 lead, Sonnet 4 subagents)
    model, _, sub_model = model.partition("+")
    sub_model = sub_model or model
    out = os.path.join(out_dir, f"{q['id']}.json")
    if os.path.exists(out):
        return q["id"], "cached"
    cwd = os.path.join(out_dir, "cwd", q["id"])  # empty folder: nothing to read locally
    os.makedirs(cwd, exist_ok=True)
    # pin every model call in the session (subagents, and the helper model that runs WebSearch) to `model`
    env = dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL=sub_model, ANTHROPIC_DEFAULT_HAIKU_MODEL=sub_model,
               ANTHROPIC_SMALL_FAST_MODEL=sub_model, **FOREGROUND)
    prompt = QUERY_TEMPLATE.format(Question=q["problem"])
    try:
        p = subprocess.run(build_cmd(arch, model, workdir, sub_model), input=prompt, capture_output=True, text=True,
                           encoding="utf-8", cwd=cwd, env=env, timeout=int(os.environ.get("BC_TIMEOUT", 3600)))
        d = json.loads(p.stdout)
    except Exception as e:  # noqa: BLE001
        d = {"error": repr(e)[:500], "stderr": (locals().get("p").stderr[-1000:] if locals().get("p") else "")}
    d["id"], d["arch"], d["model"] = q["id"], arch, model + (f"+{sub_model}" if sub_model != model else "")
    if arch == "orchestrator_workers" and "error" not in d and subagent_problem(d):
        d["error"] = subagent_problem(d)
    text = d.get("result") or ""
    if "error" in d or d.get("is_error") or not text or "hit your" in text[:200]:  # limit/harness error
        os.makedirs(out_dir + "_failed", exist_ok=True)
        json.dump(d, open(os.path.join(out_dir + "_failed", f"{q['id']}.json"), "w", encoding="utf-8"), indent=1)
        raise SystemExit(f"{q['id']}: limit or harness error; stopping so nothing invalid is recorded")
    json.dump(d, open(out + ".tmp", "w", encoding="utf-8"), indent=1)
    os.replace(out + ".tmp", out)
    return q["id"], d.get("subtype") or d.get("error", "?")


def main():
    arch, qfile, out_dir, model = sys.argv[1:5]
    par = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    workdir = os.path.dirname(os.path.abspath(qfile))
    qs = json.load(open(qfile, encoding="utf-8"))
    os.makedirs(out_dir, exist_ok=True)
    with cf.ThreadPoolExecutor(par) as ex:
        for qid, st in ex.map(lambda q: run_one(arch, q, out_dir, model, workdir), qs):
            print(arch, qid, st, flush=True)


if __name__ == "__main__":
    main()
