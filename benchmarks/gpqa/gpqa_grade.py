"""Score GPQA answers with simple-evals' ANSWER_PATTERN_MULTICHOICE.
usage: gpqa_grade.py <responses.json: {group: {qid: text}}> [gpqa_key.json]"""
import json, re, sys, collections
PAT = r"(?i)Answer[ \t]*:[ \t]*\$?([A-D])\$?"
key = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "gpqa_key.json", encoding="utf-8"))
res = json.load(open(sys.argv[1], encoding="utf-8"))
out = {}
for group, by in res.items():
    rows = {}
    for qid, text in by.items():
        m = re.search(PAT, text or "")  # simple-evals takes the first match
        rows[qid] = {"extracted": m.group(1).upper() if m else None, "correct": key[qid], "score": float(bool(m) and m.group(1).upper() == key[qid])}
    out[group] = rows
    s = sum(r["score"] for r in rows.values())
    print(f"{group:28} {s:.0f}/{len(rows)} = {s/len(rows):.0%}   unparsed: {sum(r['extracted'] is None for r in rows.values())}")
json.dump(out, open(sys.argv[1].replace(".json", "_graded.json"), "w"), indent=1)
