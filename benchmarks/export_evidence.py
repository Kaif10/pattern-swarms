"""Copy the raw logs behind the published claims into evidence/, with private details removed.

  python benchmarks/export_evidence.py swebench <bench dir>       full agent logs of the 140 SWE-bench runs, with the
                                                                  patches and official reports of the 29 Dec 2026 runs
  python benchmarks/export_evidence.py web <raw dir> <rerun dir>  step lists of the web runs (no questions or answers)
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
CODING = ("single_agent", "single_writer_reviewer", "recursive_planners", "claim_board")
CODING_RERUN = {"single_agent": "single_agent_rerun", "agent_teams": "agent_teams",
                "planner_generator_evaluator": "planner_generator_evaluator"}  # setup -> evidence folder
WEB = {"out_sa": "single_agent", "out_sh": "swarm_handoff", "out_dl": "dual_ledger"}
WEB_RERUN = {"sa": "single_agent_rerun", "ow": "orchestrator_workers"}
GRIDS = {"browsecomp": ("grid-haiku45-2026-12-16.json", "grid-bc-uneven-search-haiku45-2026-12-29.json"),
         "assistantbench": ("grid-haiku45-2026-12-16.json", "grid-ab-haiku45-2026-12-29.json")}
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
    runs = [(f"{bench}/swe/out_{s}", s, s) for s in CODING] + [(f"{bench}/rerun/swe_{s}", s, d) for s, d in CODING_RERUN.items()]
    for out, setup, folder in runs:
        for trace in sorted(glob.glob(f"{out}/runs/{setup}/*_r0/trace.jsonl")):
            task = os.path.basename(os.path.dirname(trace)).removesuffix("_r0")
            write(f"{EVIDENCE}/swebench/{folder}/logs/{task}.jsonl", open(trace, encoding="utf-8").read())
    for setup, folder in CODING_RERUN.items():
        write(f"{EVIDENCE}/swebench/{folder}/predictions.jsonl",
              open(f"{bench}/rerun/swe_{setup}/predictions.jsonl", encoding="utf-8").read())
        for rep in sorted(glob.glob(f"{bench}/rerun/swe_eval/logs/run_evaluation/ps_{setup}/*/*/report.json")):
            write(f"{EVIDENCE}/swebench/{folder}/reports/{os.path.basename(os.path.dirname(rep))}.json",
                  json.dumps(json.load(open(rep, encoding="utf-8"))) + "\n")


def web(raw, rerun):
    def rows(files, grid, benchmark, setup):
        struck = {r["instance"].rsplit("-", 1)[1][:12] for r in json.load(open(f"{ROOT}/docs/results/{grid}", encoding="utf-8"))["results"]
                  if r["family"] == benchmark and r["pattern"] == setup and r.get("contaminated")}
        for f in files:
            d = json.load(open(f, encoding="utf-8"))
            q = os.path.basename(f)[:-5]
            sessions = d.get("sessions") if isinstance(d.get("sessions"), list) else []
            stats = d.get("subagent_stats") or (sessions[0].get("subagent_stats") if sessions else None) or {}
            yield {"question": q, "correct": {"yes": q not in struck, "no": False}.get(d.get("grade")),
                   **({"struck": "benchmark answer in search results"} if q in struck else {}),
                   "steps": d.get("trace"), "sessions": d.get("calls", 1), "subagents": stats.get("spawned"),
                   "cost_usd": round(d.get("cost_usd") or d.get("total_cost_usd") or 0, 4)}

    for folder, benchmark in (("bc", "browsecomp"), ("ab", "assistantbench")):
        old, new = GRIDS[benchmark]
        cells = [(f"{raw}/{folder}/{o}/*.json", old, s, s) for o, s in WEB.items()]
        cells += [(f"{rerun}/{folder}_{o}/*.json", new, s.removesuffix("_rerun"), s) for o, s in WEB_RERUN.items()]
        for pattern, grid, setup, name in cells:
            files = glob.glob(pattern)
            if (benchmark, setup) == ("assistantbench", "dual_ledger"):  # one question was rerun after a connection error
                again = glob.glob(f"{rerun}/ab_dl/*.json")
                files = [f for f in files if os.path.basename(f) not in {os.path.basename(a) for a in again}] + again
            write(f"{EVIDENCE}/web/{benchmark}/{name}.jsonl",
                  "".join(json.dumps(r) + "\n" for r in rows(sorted(files, key=os.path.basename), grid, benchmark, setup)))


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
    {"swebench": swebench, "web": web, "tau": tau}[sys.argv[1]](*(a.replace("\\", "/") for a in sys.argv[2:]))
