"""Answer questions about generated CSV data (needs a join, filtering and tie-breaking); graded per answer."""
import json
import random
from collections import Counter, defaultdict
from fractions import Fraction

from swarmbench.task import TaskInstance, score_answers

SYL = ["ka", "ri", "mo", "ten", "sa", "lu", "vi", "dor", "ne", "pha", "zu", "bel", "qi", "ras", "om", "yel"]
REGIONS = ["North", "South", "East", "West"]
PRODUCTS = {"widget": 1250, "gasket": 399, "sprocket": 2175, "flange": 880, "bearing": 1540, "coupler": 615}
STATUSES = [("completed", 0.74), ("cancelled", 0.15), ("refunded", 0.11)]

PROMPT = """The working directory contains `customers.csv` (customer_id, name, region) and `orders.csv`
(order_id, customer_id, product, quantity, unit_price, status, date as YYYY-MM-DD).

Notes on the data: `status` is one of completed / cancelled / refunded but its capitalisation is inconsistent
and it may carry stray spaces. Only completed orders count as sales. An order's revenue is quantity x unit_price.

Answer these questions:
- total_revenue: total revenue of completed orders, as a number rounded to 2 decimals.
- top_region: the region with the highest completed revenue (ties: alphabetically first).
- top_customer: the name of the customer with the most completed orders (ties: alphabetically first name).
- top_product_by_avg_qty: the product with the highest mean quantity per completed order (ties: alphabetically first).
- customers_without_sales: how many customers in customers.csv have no completed order at all.
- best_month: the month (YYYY-MM) with the highest completed revenue (ties: earliest).

End your final message with a JSON object with exactly those six keys."""


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"data_analysis-{seed}-{difficulty}")
    n_cust, n_orders = 10 + 20 * difficulty, 150 * difficulty
    names = set()
    while len(names) < n_cust:
        names.add("".join(rng.choice(SYL) for _ in range(2)).capitalize() + " " + "".join(rng.choice(SYL) for _ in range(3)).capitalize())
    customers = [(f"C{i:03d}", name, rng.choice(REGIONS)) for i, name in enumerate(sorted(names), 1)]
    rng.shuffle(customers)
    buyers = customers[: int(n_cust * 0.85)]

    orders = []
    for i in range(1, n_orders + 1):
        cid = rng.choice(buyers)[0]
        product = rng.choice(list(PRODUCTS))
        price = PRODUCTS[product] + rng.choice([0, 0, 50, -25])
        status = rng.choices([s for s, _ in STATUSES], [w for _, w in STATUSES])[0]
        shown = rng.choice([status, status.capitalize(), status.upper(), f" {status}", f"{status} "])
        date = f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
        orders.append((f"O{i:05d}", cid, product, rng.randint(1, 9), price, status, shown, date))

    region = {cid: reg for cid, _, reg in customers}
    name_of = {cid: name for cid, name, _ in customers}
    done = [o for o in orders if o[5] == "completed"]
    rev_region, rev_month, n_orders_by, qty = defaultdict(int), defaultdict(int), Counter(), defaultdict(list)
    for _, cid, product, q, price, _, _, date in done:
        rev_region[region[cid]] += q * price
        rev_month[date[:7]] += q * price
        n_orders_by[name_of[cid]] += 1
        qty[product].append(q)

    def best(d):  # highest value, ties broken by smallest key
        return min(d, key=lambda k: (-d[k], k))

    expected = {
        "total_revenue": sum(rev_region.values()) / 100,
        "top_region": best(rev_region),
        "top_customer": best(n_orders_by),
        "top_product_by_avg_qty": best({p: Fraction(sum(v), len(v)) for p, v in qty.items()}),
        "customers_without_sales": n_cust - len(n_orders_by),
        "best_month": best(rev_month),
    }
    files = {
        "customers.csv": "customer_id,name,region\n" + "".join(f"{c},{n},{r}\n" for c, n, r in customers),
        "orders.csv": "order_id,customer_id,product,quantity,unit_price,status,date\n"
        + "".join(f"{oid},{cid},{p},{q},{price / 100:.2f},{shown},{date}\n" for oid, cid, p, q, price, _, shown, date in orders),
    }
    return TaskInstance(
        id=f"data_analysis-s{seed}-d{difficulty}", family="data_analysis", prompt=PROMPT, files=files,
        grade=lambda answer, ws: score_answers(answer, expected), reference=lambda ws: json.dumps(expected),
    )
