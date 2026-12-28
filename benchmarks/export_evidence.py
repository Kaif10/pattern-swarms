"""Copy the raw logs behind the published claims into evidence/, with private details removed.

  python benchmarks/export_evidence.py swebench <bench dir>       full agent logs of the 120 SWE-bench runs
  python benchmarks/export_evidence.py web <raw dir>              step lists of the web runs (no questions or answers)
  python benchmarks/export_evidence.py tau <sessions base>        full tau-bench chats written by tau_run.py

BrowseComp asks that its questions and answers stay offline, so web runs are published as steps, grades and costs only.
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE = os.path.join(ROOT, "evidence")
CODING = ("single_agent", "single_writer_reviewer", "planner_generator_evaluator", "recursive_planners", "claim_board",
          "agent_teams")
WEB = {"out_sa": "single_agent", "out_ow": "orchestrator_workers", "out_sh": "swarm_handoff", "out_dl": "dual_ledger"}
SEP = r"(?:\\+|/+)"
USER = os.path.basename(os.path.expanduser("~"))


def account_email():
    try:
        return json.load(open(os.path.expanduser("~/.claude.json"), encoding="utf-8"))["oauthAccount"]["emailAddress"]
    except (OSError, KeyError, ValueError):
        return ""


def clean(text):
    email = account_email()
    if email:
        text = re.sub(re.escape(email), "<operator email>", text, flags=re.I)
        text = re.sub(re.escape(email.split("@")[1]), "<operator domain>", text, flags=re.I)
    text = re.sub(rf"([A-Z]:{SEP}Users{SEP}){re.escape(USER)}", r"\1<user>", text, flags=re.I)
    return re.sub(rf"(?<![A-Za-z]){re.escape(USER)}(?![a-z])", "<user>", text, flags=re.I)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = clean(text)
    for line in text.splitlines():
        json.loads(line)  # cleaning must not break a record
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def swebench(bench):
    for setup in CODING:
        for trace in sorted(glob.glob(f"{bench}/swe/out_{setup}/runs/{setup}/*_r0/trace.jsonl")):
            task = os.path.basename(os.path.dirname(trace)).removesuffix("_r0")
            write(f"{EVIDENCE}/swebench/{setup}/logs/{task}.jsonl", open(trace, encoding="utf-8").read())


def web(raw):
    for folder, benchmark in (("bc", "browsecomp"), ("ab", "assistantbench")):
        for out, setup in WEB.items():
            rows = []
            for f in sorted(glob.glob(f"{raw}/{folder}/{out}/*.json")):
                d = json.load(open(f, encoding="utf-8"))
                rows.append({"question": os.path.basename(f)[:-5], "correct": {"yes": True, "no": False}.get(d.get("grade")),
                             "steps": d.get("trace"), "sessions": d.get("calls", 1),
                             "subagents": (d.get("subagent_stats") or {}).get("spawned"),
                             "cost_usd": round(d.get("cost_usd") or d.get("total_cost_usd") or 0, 4)})
            write(f"{EVIDENCE}/web/{benchmark}/{setup}.jsonl", "".join(json.dumps(r) + "\n" for r in rows))


def tau(base):
    for log in sorted(glob.glob(f"{base}/*/t*.log.jsonl")):
        setup, name = os.path.basename(os.path.dirname(log)), os.path.basename(log).split(".")[0]
        if setup.endswith("_failed"):
            continue
        result = json.load(open(f"{os.path.dirname(log)}/{name}.result.json", encoding="utf-8"))
        write(f"{EVIDENCE}/tau_bench/{setup}/{name}.jsonl",
              open(log, encoding="utf-8").read() + json.dumps({"event": "result", **result}) + "\n")
    aside = f"{base}/set_aside.jsonl"
    write(f"{EVIDENCE}/tau_bench/set_aside.jsonl", open(aside, encoding="utf-8").read() if os.path.exists(aside) else "")


if __name__ == "__main__":
    {"swebench": swebench, "web": web, "tau": tau}[sys.argv[1]](sys.argv[2].replace("\\", "/"))
