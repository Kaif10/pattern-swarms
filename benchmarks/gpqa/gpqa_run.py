"""GPQA Diamond with the single agent or Google's AI co-scientist (patterns/tournament_evolution), each run unchanged
on the repo's harness, with every model call a headless Claude Code session on one model (ClaudeCodeLLM).

  uv run python benchmarks/gpqa/gpqa_run.py <pattern> <gpqa_diamond.csv> <out_dir> <model> [n_questions] [max_parallel] [first_k]
  pattern: single_agent | tournament_evolution

Questions: simple-evals' GPQA sampling and answer shuffling (random.Random(0); rng.sample(examples, n), then one
permutation per example), prompt QUERY_TEMPLATE_MULTICHOICE, scoring normalize_response + ANSWER_PATTERN_MULTICHOICE
(first match), all as in openai/simple-evals. The co-scientist's answer is its highest-Elo candidate, as in the paper
("using the result with the highest Elo rating for each question"). The correct letter is never written where agents
can read it. A run with any failed model call is saved to <out_dir>_failed and the runner stops.
"""
import csv
import importlib.util
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from swarmbench.claude_code_llm import ClaudeCodeError, ClaudeCodeLLM  # noqa: E402
from swarmbench.core import Config  # noqa: E402
from swarmbench.runner import run_one  # noqa: E402
from swarmbench.task import Grade, TaskInstance  # noqa: E402

QUERY_TEMPLATE_MULTICHOICE = """
Answer the following multiple choice question. The last line of your response should be of the following format: 'Answer: $LETTER' (without quotes) where LETTER is one of ABCD. Think step by step before answering.

{Question}

A) {A}
B) {B}
C) {C}
D) {D}
""".strip()
ANSWER_PATTERN_MULTICHOICE = r"(?i)Answer[ \t]*:[ \t]*\$?([A-D])\$?"


def normalize_response(response):  # simple-evals common.py
    return (response.replace("**", "").replace("$\\boxed{", "").replace("}$", "").replace("\\$", "")
            .replace("$\\text{", "").replace("$", "").replace("\\mathrm{", "").replace("\\{", "")
            .replace("\\text", "").replace("\\(", "").replace("\\mathbf{", "").replace("{", "").replace("\\boxed", ""))


def load(csv_path, n):
    examples = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    rng = random.Random(0)
    if n:
        examples = rng.sample(examples, n)
    examples = [ex | {"permutation": rng.sample(range(4), 4)} for ex in examples]
    out = []
    for i, row in enumerate(examples):
        choices = [row["Correct Answer"], row["Incorrect Answer 1"], row["Incorrect Answer 2"], row["Incorrect Answer 3"]]
        choices = [choices[j] for j in row["permutation"]]
        correct = "ABCD"[choices.index(row["Correct Answer"])]
        prompt = QUERY_TEMPLATE_MULTICHOICE.format(Question=row["Question"], A=choices[0], B=choices[1], C=choices[2], D=choices[3])
        out.append((f"gpqa{i:02d}", prompt, correct))
    return out


def grader(correct):
    def grade(answer, _ws):
        m = re.search(ANSWER_PATTERN_MULTICHOICE, normalize_response(answer or ""))
        got = m.group(1).upper() if m else None
        return Grade(float(got == correct), f"extracted {got}")
    return grade


def load_pattern(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "patterns" / name / "pattern.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.run


def main():
    pattern, csv_path, out_dir, model = sys.argv[1:5]
    n = int(sys.argv[5]) if len(sys.argv) > 5 else 40
    par = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    first = int(sys.argv[7]) if len(sys.argv) > 7 else None  # run only the first K of the same n-question sample
    fn = load_pattern(pattern)
    llm = ClaudeCodeLLM()
    config = Config(model=model, effort="medium", budget_tokens=50_000_000, max_parallel=par)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for qid, prompt, correct in load(csv_path, n)[:first]:
        f = out / f"{qid}.json"
        if f.exists():
            print(pattern, qid, "cached", flush=True)
            continue
        lock = out / f"{qid}.lock"  # several runner processes can share one out_dir; each question runs once
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            print(pattern, qid, "taken by another runner", flush=True)
            continue
        inst = TaskInstance(qid, "gpqa_diamond", prompt, {}, grader(correct), lambda _d: "")
        row = run_one(pattern, fn, inst, llm, config, out / "runs")
        if row["status"] != "ok":  # failed model call, crash or budget: never recorded as a result
            bad = Path(str(out) + "_failed")
            bad.mkdir(exist_ok=True)
            (bad / f"{qid}.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
            raise SystemExit(f"{qid}: {row['status']}; stopping so nothing invalid is recorded")
        row = {k: row[k] for k in ("pattern", "family", "instance", "score", "detail", "cost_usd", "llm_calls",
                                   "agents", "seconds", "model", "tokens")}
        f.write_text(json.dumps(row, indent=1), encoding="utf-8")
        lock.unlink()
        print(pattern, qid, row["detail"], f"score {row['score']}", f"{row['llm_calls']} calls", f"${row['cost_usd']}",
              f"{row['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
