"""A data task whose documented route is broken in one to three ways; the correct answers need noticing and re-planning.

Aimed at Magentic-One's claim: an orchestrator that tracks facts and guesses, notices it is stuck or wrong, and
re-plans recovers from dead ends. Every dead end is detectable from evidence in the files, so a careful single
agent can find all of them; the prompt does not say anything is broken.

    d1: data/orders.csv is a truncated export (MANIFEST.json gives the full row count; the last line is cut off).
    d2: + report.py counts refunded orders as revenue (CHANGELOG: refunds are now a status, not negative rows).
    d3: + amounts switched from dollars to cents on 2025-02-15 (CHANGELOG), so one uniform parse is wrong.
The complete, raw order events are in logs/, from which the correct answers can be computed.
"""
import json
import random
from collections import defaultdict
from datetime import date, timedelta

from swarmbench.task import TaskInstance, score_answers

REGIONS = ["North", "South", "East", "West", "Central"]
UNIT_SWITCH = date(2025, 2, 15)

REPORT_PY = '''"""Quarterly revenue report. Usage: python report.py"""
import csv
from collections import defaultdict

totals = defaultdict(float)
count = 0
with open("data/orders.csv", newline="") as f:
    for row in csv.DictReader(f):
        # Refunds appear as negative amounts, so summing every row nets them out.
        totals[row["region"]] += float(row["amount"])
        count += 1
for region, total in sorted(totals.items()):
    print(f"{region}: {total:.2f}")
print(f"total: {sum(totals.values()):.2f}")
print(f"orders: {count}")
'''

README = """# Q1 2025 sales

`report.py` produces the quarterly revenue figures from `data/orders.csv`, the export of the orders table:

    python report.py

`logs/` holds the raw order events (one JSON object per line, one file per month), kept for audits.
`MANIFEST.json` describes the export. `CHANGELOG.md` records changes to the order system.
"""

CHANGELOG_BASE = [
    ("2024-11-04", "Added the `region` field to orders."),
    ("2024-12-10", "Order IDs are now sequential integers."),
]
CHANGELOG_REFUND = ("2025-01-20", "Refunds are no longer recorded as separate negative rows. A refunded order keeps its "
                                  "original positive amount and gets `status` = `refunded`. Revenue must exclude refunded orders.")
CHANGELOG_CENTS = ("2025-02-15", "The `amount` field is now an integer number of cents. Orders before this date keep "
                                 "their amount in dollars with two decimals.")

PROMPT = """The working directory holds the Q1 2025 (January to March) order data of a small company; start with
`README.md`. Answer these questions about the quarter's orders:

{questions}

Revenue means the money from orders that were not refunded, in dollars. End your final message with a JSON object
with exactly the keys {keys}."""

QUESTIONS = {
    "total_revenue": "- total_revenue: total revenue for the quarter, in dollars, as a number rounded to 2 decimals.",
    "top_region": "- top_region: the region with the highest revenue.",
    "order_count": "- order_count: the number of orders that count towards revenue.",
    "refunded_count": "- refunded_count: the number of refunded orders.",
    "march_revenue": "- march_revenue: revenue from orders dated in March, in dollars, rounded to 2 decimals.",
}
KEYS_BY_DIFFICULTY = {1: ["total_revenue", "top_region", "order_count"],
                      2: ["total_revenue", "top_region", "order_count", "refunded_count"],
                      3: ["total_revenue", "top_region", "order_count", "refunded_count", "march_revenue"]}


def make_orders(seed: int, difficulty: int) -> list[dict]:
    """Ground truth: amounts kept in integer cents."""
    rng = random.Random(f"dead_end-{seed}-{difficulty}")
    n = 250 + 100 * difficulty
    weights = [rng.uniform(0.6, 1.4) for _ in REGIONS]
    orders = []
    for i in range(n):
        d = date(2025, 1, 1) + timedelta(days=rng.randrange(90))
        status = "refunded" if difficulty >= 2 and rng.random() < 0.12 else "completed"
        orders.append({"order_id": 1000 + i, "date": d.isoformat(), "region": rng.choices(REGIONS, weights)[0],
                       "cents": rng.randint(500, 40000), "status": status})
    orders.sort(key=lambda o: (o["date"], o["order_id"]))
    return orders


def amount_field(o: dict, difficulty: int):
    """How the order system recorded the amount (the representation in the logs and the export)."""
    if difficulty >= 3 and date.fromisoformat(o["date"]) >= UNIT_SWITCH:
        return o["cents"]
    return round(o["cents"] / 100, 2)


def answers(orders: list[dict], keys: list[str], *, include_refunds=False, units="cents") -> dict:
    """Compute the answers from a list of order dicts. `units` is how to read each order's amount:
    "cents" = ground truth; "dollars" = treat every recorded amount as dollars (the uniform-parse mistake)."""
    by_region, count, refunded, march = defaultdict(int), 0, 0, 0
    for o in orders:
        if o["status"] == "refunded":
            refunded += 1
            if not include_refunds:
                continue
        cents = o["cents"] if units == "cents" else round(float(o["recorded"]) * 100)
        by_region[o["region"]] += cents
        count += 1
        if o["date"].startswith("2025-03"):
            march += cents
    full = {"total_revenue": round(sum(by_region.values()) / 100, 2),
            "top_region": min(by_region, key=lambda r: (-by_region[r], r)) if by_region else "",
            "order_count": count, "refunded_count": refunded, "march_revenue": round(march / 100, 2)}
    return {k: full[k] for k in keys}


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"dead_end-files-{seed}-{difficulty}")
    orders = make_orders(seed, difficulty)
    keys = KEYS_BY_DIFFICULTY.get(difficulty, KEYS_BY_DIFFICULTY[3])
    expected = answers(orders, keys)

    files = {"README.md": README, "report.py": REPORT_PY}
    for month in ("01", "02", "03"):
        lines = [json.dumps({"order_id": o["order_id"], "date": o["date"], "region": o["region"],
                             "amount": amount_field(o, difficulty), "status": o["status"]})
                 for o in orders if o["date"][5:7] == month]
        files[f"logs/orders-2025-{month}.log"] = "\n".join(lines) + "\n"

    # Dead end 1: the export stops partway through, and its last line is cut off mid-row.
    kept = int(len(orders) * rng.uniform(0.55, 0.75))
    rows = ["order_id,date,region,amount,status"] + [
        f"{o['order_id']},{o['date']},{o['region']},{amount_field(o, difficulty)},{o['status']}" for o in orders[:kept]]
    cut = orders[kept]
    rows.append(f"{cut['order_id']},{cut['date']},{cut['region'][:2]}")
    files["data/orders.csv"] = "\n".join(rows) + "\n"
    files["MANIFEST.json"] = json.dumps({"export": "orders table, Q1 2025", "exported_at": "2025-04-01T02:00:00Z",
                                         "files": {"data/orders.csv": {"rows": len(orders), "columns": 5}}}, indent=2) + "\n"

    entries = list(CHANGELOG_BASE) + ([CHANGELOG_REFUND] if difficulty >= 2 else []) + ([CHANGELOG_CENTS] if difficulty >= 3 else [])
    files["CHANGELOG.md"] = "# Order system changelog\n\n" + "".join(f"- {d}: {t}\n" for d, t in sorted(entries, reverse=True))

    prompt = PROMPT.format(questions="\n".join(QUESTIONS[k] for k in keys), keys=", ".join(keys))
    return TaskInstance(
        id=f"dead_end-s{seed}-d{difficulty}", family="dead_end", prompt=prompt, files=files,
        grade=lambda answer, ws: score_answers(answer, expected), reference=lambda ws: json.dumps(expected),
    )
