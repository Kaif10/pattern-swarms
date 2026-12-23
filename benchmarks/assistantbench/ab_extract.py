"""Sensitivity check for AssistantBench scoring: the same answer-extraction step applied to every setup.

  python ab_extract.py <dev.jsonl> <out_dir> [model] [parallel]

AssistantBench's scorer compares the answer text with the gold answer, so a correct answer wrapped in prose
("Based on my research, I found that ...") scores lower than the same answer given bare. The setups differ in how
they format answers: the multi-agent setups mostly give bare answers, the single agent mostly prose. This applies
one identical extraction call to every saved answer (no tools; the model sees only the question and the response,
and is told not to add or correct anything) and writes a copy of each result file to <out_dir>_extracted with
`answer` replaced and the original kept as `original_answer`. The original results are unchanged; the extracted
copies are scored by build_grid.py like any other cell.
"""
import concurrent.futures as cf
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ab_run import ANSWER_FORMAT, claude  # noqa: E402

PROMPT = """Below are a question and a response to it. Extract the final answer the response gives, rewritten in this format:
{fmt}

Use only what the response says. Do not add, correct or complete anything, and do not answer the question yourself. If the response gives no answer, reply with exactly: (no answer)

# Question
{question}

# Response
{response}"""


def main():
    dev, out_dir = sys.argv[1:3]
    model = sys.argv[3] if len(sys.argv) > 3 else "claude-haiku-4-5"
    par = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    tasks = {q["id"][:12]: q["task"] for q in (json.loads(x) for x in open(dev, encoding="utf-8") if x.strip())}
    dest = out_dir.rstrip("/\\") + "_extracted"
    cwd = os.path.join(dest, "cwd")
    os.makedirs(cwd, exist_ok=True)

    def one(f):
        out = os.path.join(dest, os.path.basename(f))
        if os.path.exists(out):
            return os.path.basename(f), "cached"
        d = json.load(open(f, encoding="utf-8"))
        resp = (d.get("answer") or "").strip()
        text, _usage, cost = claude(PROMPT.format(fmt=ANSWER_FORMAT, question=tasks[d["id"][:12]], response=resp),
                                    model, None, "", cwd)
        if text.startswith("(error:") or "hit your" in text[:80]:
            raise SystemExit(f"{f}: extraction failed: {text[:200]}")
        d["original_answer"], d["answer"] = resp, text.strip()
        d["extraction"] = {"model": model, "cost_usd": cost}
        json.dump(d, open(out, "w", encoding="utf-8"), indent=1)
        return os.path.basename(f), text.strip()[:60].replace("\n", " | ")

    files = sorted(glob.glob(os.path.join(out_dir, "*.json")))
    with cf.ThreadPoolExecutor(par) as ex:
        for name, st in ex.map(one, files):
            print(name, st, flush=True)


if __name__ == "__main__":
    main()
