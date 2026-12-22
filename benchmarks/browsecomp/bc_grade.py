"""Grade BrowseComp responses with simple-evals' GRADER_TEMPLATE (verbatim), one headless judge session per
response, no tools. Correct answers are decrypted in memory only, after solving has finished.

  python bc_grade.py <browse_comp_test_set.csv> <n_sample> <judge_model> <out_dir> [<out_dir> ...]
"""
import base64
import concurrent.futures as cf
import csv
import glob
import hashlib
import json
import os
import random
import re
import subprocess
import sys

csv.field_size_limit(10**9)
GRADER_TEMPLATE = """
Judge whether the following [response] to [question] is correct or not based on the precise and unambiguous [correct_answer] below.

[question]: {question}

[response]: {response}

Your judgement must be in the format and criteria specified below:

extracted_final_answer: The final exact answer extracted from the [response]. Put the extracted answer as 'None' if there is no exact, final answer to extract from the response.

[correct_answer]: {correct_answer}

reasoning: Explain why the extracted_final_answer is correct or incorrect based on [correct_answer], focusing only on if there are meaningful differences between [correct_answer] and the extracted_final_answer. Do not comment on any background to the problem, do not attempt to solve the problem, do not argue for any answer different than [correct_answer], focus only on whether the answers match.

correct: Answer 'yes' if extracted_final_answer matches the [correct_answer] given above, or is within a small margin of error for numerical problems. Answer 'no' otherwise, i.e. if there if there is any inconsistency, ambiguity, non-equivalency, or if the extracted answer is incorrect.


confidence: The extracted confidence score between 0|\\%| and 100|\\%| from [response]. Put 100 if there is no confidence score available.
""".strip()


def derive_key(password, length):
    key = hashlib.sha256(password.encode()).digest()
    return key * (length // len(key)) + key[: length % len(key)]


def decrypt(ciphertext_b64, password):
    enc = base64.b64decode(ciphertext_b64)
    return bytes(a ^ b for a, b in zip(enc, derive_key(password, len(enc)))).decode()


def judge(prompt, model):
    cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--strict-mcp-config",
           "--setting-sources", "", "--tools", ""]
    env = dict(os.environ, ANTHROPIC_DEFAULT_HAIKU_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model)
    text = ""
    for _ in range(3):
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", env=env, timeout=600)
            text = json.loads(p.stdout).get("result") or ""
        except Exception:  # noqa: BLE001
            continue
        m = re.search(r"correct:\s*\**\s*(yes|no)", text, re.IGNORECASE)  # simple-evals: r"correct: (yes|no)"
        if m:
            return m.group(1).lower(), text
    return None, text  # no parsable verdict after 3 tries: left ungraded, never counted as wrong


def main():
    csv_path, n, model, outs = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    sample = random.Random(0).sample(rows, n)
    key = {f"bc{i:02d}": (decrypt(r["problem"], r["canary"]), decrypt(r["answer"], r["canary"])) for i, r in enumerate(sample)}
    jobs = []
    for out in outs:
        for f in sorted(glob.glob(os.path.join(out, "bc*.json"))):
            d = json.load(open(f, encoding="utf-8"))
            if "grade" in d:
                continue
            q, a = key[d["id"]]
            jobs.append((f, d, GRADER_TEMPLATE.format(question=q, response=d.get("result") or "", correct_answer=a)))

    def work(job):
        f, d, prompt = job
        verdict, text = judge(prompt, model)
        if verdict is None:  # build_grid.py reports the question as "not graded" and refuses to publish the cell
            print("NO PARSABLE VERDICT:", f, flush=True)
            return f, None
        d["grade"], d["grader_output"] = verdict, text
        json.dump(d, open(f, "w", encoding="utf-8"), indent=1)
        return f, verdict

    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(work, jobs))
    for out in outs:
        ds = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(out, "bc*.json")))]
        ok = sum(d.get("grade") == "yes" for d in ds)
        cost = sum(d.get("total_cost_usd") or 0 for d in ds)
        print(f"{out}: {ok}/{len(ds)} correct, solver cost ${cost:.2f}")


if __name__ == "__main__":
    main()
