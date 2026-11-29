"""Multi-hop questions over many generated memos with planted distractors; graded per answer.

Each fact chain (manager -> product -> supplier -> city / founding year) is spread across three
documents, so answering needs broad reading and joining, which is where fan-out should help.
"""
import json
import random

from swarmbench.task import TaskInstance, score_answers

SYL = ["vel", "tra", "ko", "min", "sar", "ule", "dov", "ix", "pa", "nor", "que", "zam", "bri", "tho", "esk", "ly", "gan", "ur"]
FILLER = [
    "The quarterly review was moved to accommodate the facilities audit.",
    "Travel requests must be filed two weeks ahead, as before.",
    "Several teams reported that the new ticketing workflow reduced turnaround.",
    "The cafeteria survey results will be circulated separately.",
    "Reminder: badge renewals close at the end of the month.",
    "Parking on the east side remains restricted during resurfacing.",
    "The archive migration finished ahead of schedule with no data loss.",
    "Feedback on the onboarding guide is welcome until the next cycle.",
    "Budget templates were updated; please discard older copies.",
    "The mentoring programme is accepting a second cohort.",
]


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"multi_doc-{seed}-{difficulty}")
    used = set()

    def word(n=2):
        while True:
            w = "".join(rng.choice(SYL) for _ in range(n)).capitalize()
            if w not in used:
                used.add(w)
                return w

    n_products = 4 + 2 * difficulty
    n_suppliers = n_products // 2
    cities = [f"Port {word()}" for _ in range(n_suppliers)]  # one city is shared by two suppliers
    suppliers = []
    years = rng.sample(range(1950, 2020), n_suppliers)
    for i in range(n_suppliers):
        suppliers.append({
            "name": f"{word()} {rng.choice(['Industries', 'Works', 'Labs', 'Group'])}",
            "city": cities[max(i - 1, 0)], "year": years[i],
            "warehouse": rng.choice([c for c in cities if c != cities[max(i - 1, 0)]] or cities),
        })
    products = []
    for i in range(n_products):
        sup = suppliers[i] if i < n_suppliers else rng.choice(suppliers)
        products.append({
            "name": f"{word()}-{rng.randint(100, 999)}", "supplier": sup,
            "rejected": rng.choice([s for s in suppliers if s is not sup]),
            "manager": f"{word()} {word(3)}", "former": f"{word()} {word(3)}",
        })

    def pad(*facts):
        lines = rng.sample(FILLER, rng.randint(3, 5)) + list(facts)
        rng.shuffle(lines)
        return " ".join(lines)

    docs = []
    for p in products:
        docs.append(("Team update", pad(
            f"{p['manager']} currently manages the {p['name']} line.",
            f"{p['former']} managed the {p['name']} line until last year and has since moved to an advisory role.")))
        docs.append(("Sourcing note", pad(
            f"Components for {p['name']} are supplied exclusively by {p['supplier']['name']}.",
            f"An earlier bid for {p['name']} from {p['rejected']['name']} was rejected.")))
    for s in suppliers:
        docs.append(("Supplier profile", pad(
            f"{s['name']} is headquartered in {s['city']} and was founded in {s['year']}.",
            f"{s['name']} also maintains a regional warehouse in {s['warehouse']}.")))
    rng.shuffle(docs)
    files = {f"docs/memo_{i:03d}.md": f"# {title} {i:03d}\n\n{body}\n" for i, (title, body) in enumerate(docs, 1)}

    a, b, c = rng.sample(products, 3)
    city = rng.choice(sorted({s["city"] for s in suppliers}))
    newest = max(suppliers, key=lambda s: s["year"])
    expected = {
        "q1": a["supplier"]["city"],
        "q2": b["supplier"]["year"],
        "q3": sum(p["supplier"]["city"] == city for p in products),
        "q4": min(p["manager"] for p in products if p["supplier"] is newest),
        "q5": c["manager"],
    }
    prompt = (
        f"The `docs/` folder in the working directory holds {len(files)} internal memos. Answer from the memos only.\n\n"
        f"- q1: In which city is the supplier of the product line currently managed by {a['manager']} headquartered?\n"
        f"- q2: In what year was the supplier of the product line currently managed by {b['manager']} founded? (integer)\n"
        f"- q3: How many product lines are supplied by suppliers headquartered in {city}? (integer)\n"
        "- q4: Who currently manages a product line supplied by the most recently founded supplier? "
        "If there are several, give the alphabetically first full name.\n"
        f"- q5: {c['former']} used to manage a product line. Who manages that line now?\n\n"
        "End your final message with a JSON object with keys q1 to q5."
    )
    return TaskInstance(
        id=f"multi_doc-s{seed}-d{difficulty}", family="multi_doc", prompt=prompt, files=files,
        grade=lambda answer, ws: score_answers(answer, expected), reference=lambda ws: json.dumps(expected),
    )
