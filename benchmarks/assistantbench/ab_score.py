"""Score AssistantBench answers with the official leaderboard scorer (question_scorer from the
AssistantBench/leaderboard Hugging Face space, evaluation/ folder, unmodified).

  python ab_score.py <official_dir> <dev.jsonl> <out_dir> [<out_dir> ...]

Only harness text is removed before scoring: the "Sources:" list Claude Code's WebSearch tool appends to a
reply. Prints the mean accuracy (the leaderboard's headline metric) and the exact-match count (accuracy 1).
"""
import glob
import json
import os
import re
import sys

official, dev, outs = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, official)
from evaluation.evaluator import question_scorer  # noqa: E402

gold = {q["id"]: q["answer"] for q in (json.loads(x) for x in open(dev, encoding="utf-8") if x.strip())}


def clean(ans):
    ans = re.split(r"\n\s*Sources:\s*\n", ans)[0]
    return ans.strip()


summary = {}
for out in outs:
    rows = []
    for f in sorted(glob.glob(os.path.join(out, "*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        acc, has = question_scorer(clean(d["answer"]), gold[d["id"]])
        rows.append({"id": d["id"], "accuracy": float(acc), "has_answer": float(has), "calls": d.get("calls"),
                     "cost_usd": d.get("cost_usd"), "trace": d.get("trace")})
    n = len(rows)
    acc = sum(r["accuracy"] for r in rows) / n if n else 0
    em = sum(r["accuracy"] == 1 for r in rows)
    summary[out] = {"n": n, "accuracy": round(acc, 3), "exact_match": em,
                    "answer_rate": round(sum(r["has_answer"] for r in rows) / n, 3) if n else 0,
                    "cost_usd": round(sum(r["cost_usd"] or 0 for r in rows), 2), "rows": rows}
    print(f"{out}: n={n} accuracy={acc:.3f} exact={em}/{n} cost=${summary[out]['cost_usd']}")
json.dump(summary, open("ab_scores.json", "w", encoding="utf-8"), indent=1)
