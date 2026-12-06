"""Pair solver responses with the decrypted correct answers for the judge workflow. Run only after solving is done."""
import base64, csv, hashlib, json, random, sys
csv.field_size_limit(10**9)

def decrypt(c, pw):
    enc = base64.b64decode(c); k = hashlib.sha256(pw.encode()).digest()
    k = k * (len(enc) // len(k)) + k[: len(enc) % len(k)]
    return bytes(a ^ b for a, b in zip(enc, k)).decode()

n = int(sys.argv[2])
rows = list(csv.DictReader(open("browse_comp_test_set.csv", encoding="utf-8")))
sample = random.Random(0).sample(rows, n)
key = {f"bc{i:02d}": (decrypt(r["problem"], r["canary"]), decrypt(r["answer"], r["canary"])) for i, r in enumerate(sample)}
responses = json.load(open(sys.argv[1], encoding="utf-8"))  # {pattern: {qid: response}} or {qid: response}
if all(isinstance(v, str) or v is None for v in responses.values()):
    responses = {"single_agent": responses}
items = [{"key": f"{p}|{q}", "pattern": p, "id": q, "question": key[q][0], "response": r or "(no response)", "correct_answer": key[q][1]}
         for p, by in responses.items() for q, r in by.items()]
json.dump({"items": items, "keys": [i["key"] for i in items]}, open(sys.argv[3], "w", encoding="utf-8"))
print(len(items), "items to judge")
