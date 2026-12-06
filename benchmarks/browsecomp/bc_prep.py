import base64, csv, hashlib, json, random, sys
csv.field_size_limit(10**9)

def derive_key(password, length):
    key = hashlib.sha256(password.encode()).digest()
    return key * (length // len(key)) + key[: length % len(key)]

def decrypt(ciphertext_b64, password):
    enc = base64.b64decode(ciphertext_b64)
    return bytes(a ^ b for a, b in zip(enc, derive_key(password, len(enc)))).decode()

rows = list(csv.DictReader(open("browse_comp_test_set.csv", encoding="utf-8")))
print("columns:", list(rows[0]), "| rows:", len(rows))
sample = random.Random(0).sample(rows, int(sys.argv[1]))  # official sampling (simple-evals, num_examples)
qs = [{"id": f"bc{i:02d}", "problem": decrypt(r["problem"], r["canary"])} for i, r in enumerate(sample)]
json.dump(qs, open("bc_questions.json", "w", encoding="utf-8"), indent=1)  # questions only; answers are never written to disk
print(len(qs), "questions; first:", qs[0]["problem"][:160].replace("\n", " "))
