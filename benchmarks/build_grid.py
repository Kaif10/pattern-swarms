"""Build the published architecture-by-benchmark grid from the raw run outputs, and refuse to write it if any
cell fails the audit. Every number in the output is recomputed here from raw files:

  tau-bench retail  tau_session.py reward (tau-bench's Env.calculate_reward) on each session folder
  BrowseComp        the "grade" bc_grade.py stored (simple-evals GRADER_TEMPLATE judge)
  AssistantBench    the official question_scorer (via ab_score.clean + evaluation.evaluator)
  GPQA Diamond      the extracted letter compared with the correct letter, recomputed from the CSV with
                    gpqa_run.load (simple-evals sampling and option shuffling)
  SWE-bench         "resolved" in the official harness's report.json, for the exact patch the run produced

Audit, per cell: the expected number of instances is present; no instance shows a usage-limit or harness error
(failed_calls > 0, is_error, "hit your ... limit", "(error:"); every BrowseComp answer is graded.
Answers themselves are not published (BrowseComp asks that its answers not appear online); only scores.

  python benchmarks/build_grid.py <config.json> <out.json> [--allow-incomplete]

config.json: {"run": "...", "tau_py": ".../tau_session.py", "ab_official": "...", "ab_dev": ".../dev.jsonl",
              "cells": [{"benchmark": "tau_retail"|"browsecomp"|"assistantbench", "pattern": "...",
                         "config": "...", "dirs": {...}}]}
  Optional per cell: "contaminated": {"<instance id or prefix>": "<reason>"}. Such an answer was found on
  the benchmark's own published data (e.g. its Hugging Face page), so it is scored 0 and the reason recorded.
  tau_retail dirs: {"t<N>": "<session folder>"} or {"base": "<folder holding t0..t19>"}; n tasks = 20
  browsecomp / assistantbench / gpqa dirs: {"base": "<out_dir>"}; gpqa also needs "gpqa_csv" in config
  swebench_verified dirs: {"base": "<out_dir>"}; config needs "swe_reports" (the harness's logs/run_evaluation,
  with one run per setup named ps_<pattern>, and ps_gold for the benchmark's own fixes, which must all pass)
"""
import glob
import json
import os
import re
import subprocess
import sys

EXPECTED = {"tau_retail": 20, "browsecomp": 50, "assistantbench": 33, "gpqa_diamond": 40, "swebench_verified": 20}
LIMIT_RE = re.compile(r"hit your .{0,40}limit|^\(error:", re.IGNORECASE)


def tau_cell(cfg, cell, problems):
    dirs = dict(cell["dirs"])
    base = dirs.pop("base", None)
    rows = []
    for t in range(EXPECTED["tau_retail"]):
        d = dirs.get(f"t{t}") or (os.path.join(base, f"t{t}") if base else None)
        if not d or not os.path.isdir(d):
            problems.append(f"t{t}: missing session folder")
            continue
        r, res = {}, d + ".result.json"  # written by tau_run.py and tau_m1.py: cost, failed calls
        if os.path.exists(res):
            r = json.load(open(res, encoding="utf-8"))
            if r.get("failed_calls"):
                problems.append(f"t{t}: {r['failed_calls']} failed calls")
        subprocess.run([sys.executable, cfg["tau_py"], "finish", d, "end"], capture_output=True)
        p = subprocess.run([sys.executable, cfg["tau_py"], "reward", d], capture_output=True, text=True)
        if p.returncode or not p.stdout.strip():
            problems.append(f"t{t}: reward failed {p.stderr[-200:]}")
            continue
        rw = json.loads(p.stdout)
        rows.append({"instance": f"tau_retail-test-t{t:02d}", "score": float(rw["reward"]),
                     "detail": f"{rw.get('num_actions')} store actions",
                     **({"cost_usd": r["cost_usd"]} if "cost_usd" in r else {})})
    return rows


def bc_cell(cfg, cell, problems):
    rows = []
    for f in sorted(glob.glob(os.path.join(cell["dirs"]["base"], "bc*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        text = d.get("result") or ""
        if d.get("failed_calls") or d.get("is_error") or LIMIT_RE.search(text[:200]):
            problems.append(f"{d['id']}: limit or harness error")
        if d.get("grade") not in ("yes", "no"):
            problems.append(f"{d['id']}: not graded")
        cost = d.get("cost_usd", d.get("total_cost_usd"))
        rows.append({"instance": f"browsecomp-{d['id']}", "score": 1.0 if d.get("grade") == "yes" else 0.0,
                     "cost_usd": round(cost or 0, 4)})
    return rows


def ab_cell(cfg, cell, problems):
    sys.path.insert(0, cfg["ab_official"])
    from evaluation.evaluator import question_scorer  # noqa: E402
    gold = {q["id"]: q["answer"] for q in (json.loads(x) for x in open(cfg["ab_dev"], encoding="utf-8") if x.strip())}
    rows = []
    for f in sorted(glob.glob(os.path.join(cell["dirs"]["base"], "*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        ans = d.get("answer") or ""
        if d.get("failed_calls") or LIMIT_RE.search(ans[:200]):
            problems.append(f"{d['id']}: limit or harness error")
        acc, _ = question_scorer(re.split(r"\n\s*Sources:\s*\n", ans)[0].strip(), gold[d["id"]])
        rows.append({"instance": f"assistantbench-dev-{d['id']}", "score": round(float(acc), 4),
                     "cost_usd": round(d.get("cost_usd") or 0, 4)})
    return rows


def gpqa_cell(cfg, cell, problems):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpqa"))
    from gpqa_run import load  # noqa: E402
    key = {qid: correct for qid, _p, correct in load(cfg["gpqa_csv"], 40)}
    rows = []
    for f in sorted(glob.glob(os.path.join(cell["dirs"]["base"], "gpqa*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        qid = d["instance"]
        got = (d.get("detail") or "").replace("extracted ", "").strip()
        score = float(got == key[qid])
        if score != d.get("score"):
            problems.append(f"{qid}: stored score {d.get('score')} != recomputed {score}")
        if any(m != cell.get("model", "claude-haiku-4-5") for m in str(d.get("model", "")).split(",") if m):
            problems.append(f"{qid}: served by {d.get('model')}")
        rows.append({"instance": f"gpqa_diamond-{qid}", "score": score, "cost_usd": round(d.get("cost_usd") or 0, 4),
                     "detail": f"{d.get('llm_calls')} model calls"})
    return rows


def swe_cell(cfg, cell, problems):
    def report(run, iid):
        found = glob.glob(os.path.join(cfg["swe_reports"], f"ps_{run}", "*", iid, "report.json"))
        if len(found) != 1:
            problems.append(f"{iid}: {len(found)} reports for {run}")
            return None, None
        return json.load(open(found[0], encoding="utf-8"))[iid], os.path.dirname(found[0])

    def norm(text):
        return text.replace("\r\n", "\n").strip()

    base, rows = cell["dirs"]["base"], []
    preds = {}
    for line in open(os.path.join(base, "predictions.jsonl"), encoding="utf-8"):
        if line.strip():
            d = json.loads(line)
            preds[d["instance_id"]] = d["model_patch"]
    for iid in sorted(preds):
        d = json.load(open(os.path.join(base, iid + ".json"), encoding="utf-8"))
        gold, _ = report("gold", iid)
        if norm(preds[iid]):
            rep, folder = report(cell["pattern"], iid)
        else:  # the official harness doesn't test an empty patch: it lists it as empty and counts it unresolved
            rep, folder = {"resolved": False}, None
        if not rep or not gold:
            continue
        if not gold["resolved"]:
            problems.append(f"{iid}: the benchmark's own fix did not pass")
        if rep.get("infra_failure"):
            problems.append(f"{iid}: harness infrastructure failure")
        if folder and norm(open(os.path.join(folder, "patch.diff"), encoding="utf-8", newline="").read()) != norm(preds[iid]):
            problems.append(f"{iid}: the scored patch is not the run's patch")
        if d.get("failed_calls"):
            problems.append(f"{iid}: {d['failed_calls']} failed calls")
        if any(m != cell.get("model", "claude-haiku-4-5") for m in str(d.get("model", "")).split(",") if m):
            problems.append(f"{iid}: served by {d.get('model')}")
        rows.append({"instance": f"swebench_verified-{iid}", "score": float(rep["resolved"]),
                     "cost_usd": round(d.get("cost_usd") or 0, 4), "detail": f"{d.get('llm_calls')} model calls"})
    return rows


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    out, allow = sys.argv[2], "--allow-incomplete" in sys.argv
    results, summary, bad = [], [], 0
    for cell in cfg["cells"]:
        bm, problems = cell["benchmark"], []
        rows = {"tau_retail": tau_cell, "browsecomp": bc_cell, "assistantbench": ab_cell,
                "gpqa_diamond": gpqa_cell, "swebench_verified": swe_cell}[bm](cfg, cell, problems)
        for r in rows:
            for key, why in cell.get("contaminated", {}).items():
                if key in r["instance"]:
                    r["original_score"], r["score"], r["contaminated"] = r["score"], 0.0, why
        n = len(rows)
        want = cell.get("expected", EXPECTED[bm])  # a cell may run a stated subset, e.g. the first 20 questions
        if n != want:
            problems.append(f"{n} instances, expected {want}")
        total = sum(r["score"] for r in rows)
        cost = sum(r.get("cost_usd") or 0 for r in rows)
        summary.append({"benchmark": bm, "pattern": cell["pattern"], "config": cell.get("config", ""), "n": n,
                        "score_sum": round(total, 3), "mean": round(total / n, 3) if n else None,
                        "solver_cost_usd": round(cost, 2) if cost else None, "audit": problems or "clean"})
        for r in rows:
            results.append({"pattern": cell["pattern"], "family": bm, **r})
        flag = "OK " if not problems else "BAD"
        print(f"{flag} {bm:15s} {cell['pattern']:22s} {total:6.2f}/{n}  {problems[:3] if problems else ''}")
        bad += bool(problems)
    if bad and not allow:
        sys.exit(f"{bad} cell(s) failed the audit; nothing written")
    json.dump({"run": cfg["run"], "summary": summary, "results": results}, open(out, "w", encoding="utf-8"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
