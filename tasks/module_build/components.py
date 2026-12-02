"""The module_build catalogue: each component's spec section, reference implementation and hidden checks.

`shop/errors.py` (ShopError) is shared infrastructure included in every instance; every component raises it.
Hidden checks use `check` and `raises` from swarmbench.task.run_checks.
"""

ERRORS = '''class ShopError(Exception):
    """Raised by every shop module for invalid input or a forbidden operation."""
'''

COMPONENTS = {
    "money": {
        "spec": """### shop.money
- `parse_money(text: str) -> int`: parse an amount such as `"$1,234.50"`, `"-$5"`, `"$0.07"` into integer cents. A leading `-` before `$` makes it negative. Commas are thousands separators. At most two decimal digits. Anything else (missing `$`, letters, three decimals, empty) raises `ShopError`.
- `format_money(cents: int) -> str`: the inverse, always with two decimals and thousands separators: `format_money(123450) == "$1,234.50"`, `format_money(-500) == "-$5.00"`.""",
        "code": '''import re
from shop.errors import ShopError

_MONEY = re.compile(r"^(-)?\\$(\\d{1,3}(?:,\\d{3})*|\\d+)(?:\\.(\\d{1,2}))?$")


def parse_money(text):
    m = _MONEY.match(text.strip()) if isinstance(text, str) else None
    if not m:
        raise ShopError(f"not an amount: {text!r}")
    whole = int(m.group(2).replace(",", ""))
    frac = int((m.group(3) or "0").ljust(2, "0"))
    cents = whole * 100 + frac
    return -cents if m.group(1) else cents


def format_money(cents):
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return f"{sign}${whole:,}.{frac:02d}"
''',
        "checks": '''@check
def money_parse():
    from shop.money import parse_money
    assert parse_money("$1,234.50") == 123450 and parse_money("-$5") == -500 and parse_money("$0.07") == 7
    assert parse_money("$12.5") == 1250 and parse_money("$1000") == 100000
    for bad in ["12.00", "$1.234", "$abc", "", "$-5"]:
        assert raises(ShopError, parse_money, bad), bad

@check
def money_format():
    from shop.money import format_money, parse_money
    assert format_money(123450) == "$1,234.50" and format_money(-500) == "-$5.00" and format_money(7) == "$0.07"
    assert format_money(100000000) == "$1,000,000.00" and parse_money(format_money(98765)) == 98765
''',
    },
    "tax": {
        "spec": """### shop.tax
- `apply_tax(cents: int, rate_bp: int) -> int`: the amount plus tax at `rate_bp` basis points (1 bp = 0.01%), rounded to the nearest cent with halves rounded away from zero. `apply_tax(1000, 825) == 1083` (82.5 cents rounds to 83). Negative `rate_bp` raises `ShopError`.
- `split_evenly(cents: int, parts: int) -> list[int]`: split into `parts` shares that sum exactly to `cents`; shares differ by at most one cent and the first shares get the extra cents. `parts < 1` raises `ShopError`.""",
        "code": '''from shop.errors import ShopError


def apply_tax(cents, rate_bp):
    if rate_bp < 0:
        raise ShopError("negative tax rate")
    tax2 = abs(cents) * rate_bp * 2 // 10000  # twice the tax, in cents, truncated
    tax = (tax2 + 1) // 2
    return cents + tax if cents >= 0 else cents - tax


def split_evenly(cents, parts):
    if parts < 1:
        raise ShopError("parts must be at least 1")
    base, extra = divmod(cents, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
''',
        "checks": '''@check
def tax_apply():
    from shop.tax import apply_tax
    assert apply_tax(1000, 825) == 1083 and apply_tax(1000, 0) == 1000 and apply_tax(200, 25) == 201
    assert apply_tax(199, 25) == 199 and apply_tax(0, 900) == 0
    assert raises(ShopError, apply_tax, 100, -1)

@check
def tax_split():
    from shop.tax import split_evenly
    assert split_evenly(100, 3) == [34, 33, 33] and split_evenly(5, 5) == [1] * 5 and split_evenly(7, 2) == [4, 3]
    assert sum(split_evenly(1001, 7)) == 1001 and raises(ShopError, split_evenly, 10, 0)
''',
    },
    "inventory": {
        "spec": """### shop.inventory
- `Inventory()`: stock levels by SKU (a non-empty string).
- `add(sku, qty)`: `qty` must be a positive integer, else `ShopError`.
- `remove(sku, qty)`: `qty` must be positive; removing more than is in stock raises `ShopError` and changes nothing. Stock may reach exactly 0.
- `count(sku) -> int`: 0 for unknown SKUs.
- `skus() -> list[str]`: SKUs with stock above 0, sorted.""",
        "code": '''from shop.errors import ShopError


class Inventory:
    def __init__(self):
        self._stock = {}

    def add(self, sku, qty):
        if not isinstance(qty, int) or qty <= 0:
            raise ShopError("quantity must be a positive integer")
        self._stock[sku] = self._stock.get(sku, 0) + qty

    def remove(self, sku, qty):
        if not isinstance(qty, int) or qty <= 0:
            raise ShopError("quantity must be a positive integer")
        if self._stock.get(sku, 0) < qty:
            raise ShopError(f"not enough {sku}")
        self._stock[sku] -= qty

    def count(self, sku):
        return self._stock.get(sku, 0)

    def skus(self):
        return sorted(s for s, q in self._stock.items() if q > 0)
''',
        "checks": '''@check
def inventory_basic():
    from shop.inventory import Inventory
    inv = Inventory(); inv.add("b", 2); inv.add("a", 1); inv.add("b", 3)
    assert inv.count("b") == 5 and inv.count("zzz") == 0 and inv.skus() == ["a", "b"]
    inv.remove("a", 1)
    assert inv.count("a") == 0 and inv.skus() == ["b"]

@check
def inventory_errors():
    from shop.inventory import Inventory
    inv = Inventory(); inv.add("x", 2)
    assert raises(ShopError, inv.remove, "x", 3) and inv.count("x") == 2
    assert raises(ShopError, inv.add, "x", 0) and raises(ShopError, inv.remove, "x", -1) and raises(ShopError, inv.add, "x", 1.5)
''',
    },
    "csvio": {
        "spec": """### shop.csvio
- `parse_csv(text: str) -> list[list[str]]`: rows separated by `\\n` (a final newline is optional; empty lines are skipped). Fields are separated by commas. A field may be wrapped in double quotes, in which case it may contain commas and newlines, and `""` inside it stands for one `"`. An unterminated quoted field raises `ShopError`.
- `to_csv(rows: list[list[str]]) -> str`: the inverse: quote a field only if it contains a comma, a quote or a newline (doubling its quotes); end every row with `\\n`. `parse_csv(to_csv(rows)) == rows` for rows of non-empty lists.""",
        "code": '''from shop.errors import ShopError


def parse_csv(text):
    rows, row, field, i, quoted = [], [], [], 0, False
    started = False
    while i < len(text):
        ch = text[i]
        if quoted:
            if ch == '"':
                if i + 1 < len(text) and text[i + 1] == '"':
                    field.append('"'); i += 1
                else:
                    quoted = False
            else:
                field.append(ch)
        elif ch == '"':
            quoted = True; started = True
        elif ch == ",":
            row.append("".join(field)); field = []; started = True
        elif ch == "\\n":
            if started or field or row:
                row.append("".join(field)); rows.append(row)
            row, field, started = [], [], False
        else:
            field.append(ch); started = True
        i += 1
    if quoted:
        raise ShopError("unterminated quoted field")
    if started or field or row:
        row.append("".join(field)); rows.append(row)
    return rows


def to_csv(rows):
    def cell(f):
        if any(c in f for c in ',"\\n'):
            return '"' + f.replace('"', '""') + '"'
        return f
    return "".join(",".join(cell(f) for f in row) + "\\n" for row in rows)
''',
        "checks": '''@check
def csv_parse():
    from shop.csvio import parse_csv
    assert parse_csv("a,b\\n1,2\\n") == [["a", "b"], ["1", "2"]] and parse_csv("a,b") == [["a", "b"]]
    assert parse_csv('x,"y, z"\\n') == [["x", "y, z"]] and parse_csv('"say ""hi""",2') == [['say "hi"', "2"]]
    assert parse_csv('"line1\\nline2",b\\n\\nc,d\\n') == [["line1\\nline2", "b"], ["c", "d"]]
    assert parse_csv("a,,c") == [["a", "", "c"]] and raises(ShopError, parse_csv, '"open,1')

@check
def csv_roundtrip():
    from shop.csvio import parse_csv, to_csv
    rows = [["name", "note"], ["a,b", 'q"t'], ["multi\\nline", "plain"]]
    assert parse_csv(to_csv(rows)) == rows and to_csv([["a", "b"]]) == "a,b\\n" and to_csv([["a,b"]]) == '"a,b"\\n'
''',
    },
    "query": {
        "spec": """### shop.query
- `select(rows: list[dict], where: dict | None = None, order_by: str | None = None, descending: bool = False, limit: int | None = None) -> list[dict]`: keep the rows whose values equal every `where` item; sort by `order_by` if given (stable; ties keep input order; `descending` reverses the comparison but keeps ties in input order); then keep at most `limit` rows. A `where` key missing from any input row, or an `order_by` key missing from any row that passes the filter, raises `ShopError`. `limit < 0` raises `ShopError`. The input list and its dicts are not modified.
- `group_sum(rows: list[dict], key: str, value: str) -> dict`: sum `value` per distinct `key`, as a dict whose keys are in order of first appearance.""",
        "code": '''from shop.errors import ShopError


def select(rows, where=None, order_by=None, descending=False, limit=None):
    if limit is not None and limit < 0:
        raise ShopError("negative limit")
    out = []
    for r in rows:
        if where:
            missing = [k for k in where if k not in r]
            if missing:
                raise ShopError(f"unknown column {missing[0]}")
            if any(r[k] != v for k, v in where.items()):
                continue
        out.append(r)
    if order_by is not None:
        if any(order_by not in r for r in out):
            raise ShopError(f"unknown column {order_by}")
        out = sorted(out, key=lambda r: r[order_by], reverse=descending)  # stable both ways
    return out if limit is None else out[:limit]


def group_sum(rows, key, value):
    totals = {}
    for r in rows:
        totals[r[key]] = totals.get(r[key], 0) + r[value]
    return totals
''',
        "checks": '''@check
def query_select():
    from shop.query import select
    rows = [{"n": "a", "c": "x", "v": 3}, {"n": "b", "c": "y", "v": 1}, {"n": "c", "c": "x", "v": 3}, {"n": "d", "c": "x", "v": 2}]
    snapshot = [dict(r) for r in rows]
    assert [r["n"] for r in select(rows, where={"c": "x"})] == ["a", "c", "d"]
    assert [r["n"] for r in select(rows, order_by="v")] == ["b", "d", "a", "c"]
    assert [r["n"] for r in select(rows, order_by="v", descending=True)] == ["a", "c", "d", "b"]
    assert [r["n"] for r in select(rows, where={"c": "x"}, order_by="v", limit=2)] == ["d", "a"]
    assert rows == snapshot and select(rows, limit=0) == []

@check
def query_errors_and_groups():
    from shop.query import select, group_sum
    rows = [{"k": "p", "v": 2}, {"k": "q", "v": 5}, {"k": "p", "v": 4}]
    assert raises(ShopError, lambda: select(rows, where={"zz": 1})) and raises(ShopError, lambda: select(rows, order_by="zz"))
    assert raises(ShopError, lambda: select(rows, limit=-1))
    g = group_sum(rows, "k", "v")
    assert g == {"p": 6, "q": 5} and list(g) == ["p", "q"]
''',
    },
    "units": {
        "spec": """### shop.units
- `convert(value: float, from_unit: str, to_unit: str) -> float`: convert between lengths `mm`, `cm`, `m`, `km`, `in` (25.4 mm), `ft` (12 in) and `yd` (3 ft), or between masses `g`, `kg`, `lb` (453.59237 g) and `oz` (1/16 lb). Converting between a length and a mass, or an unknown unit, raises `ShopError`. Results are exact up to floating-point rounding.""",
        "code": '''from shop.errors import ShopError

_LENGTH_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "km": 1_000_000.0, "in": 25.4, "ft": 304.8, "yd": 914.4}
_MASS_G = {"g": 1.0, "kg": 1000.0, "lb": 453.59237, "oz": 453.59237 / 16}


def convert(value, from_unit, to_unit):
    for table in (_LENGTH_MM, _MASS_G):
        if from_unit in table and to_unit in table:
            return value * table[from_unit] / table[to_unit]
    raise ShopError(f"cannot convert {from_unit} to {to_unit}")
''',
        "checks": '''@check
def units_convert():
    from shop.units import convert
    close = lambda a, b: abs(a - b) < 1e-9 * max(1, abs(b))
    assert close(convert(1, "ft", "in"), 12) and close(convert(3, "ft", "yd"), 1) and close(convert(1, "km", "cm"), 100000)
    assert close(convert(1, "in", "mm"), 25.4) and close(convert(2, "lb", "oz"), 32) and close(convert(1, "kg", "lb"), 1000 / 453.59237)
    assert raises(ShopError, convert, 1, "kg", "m") and raises(ShopError, convert, 1, "parsec", "m")
''',
    },
    "scheduler": {
        "spec": """### shop.scheduler
- `topo_order(deps: dict[str, list[str]]) -> list[str]`: an order of all jobs in which every job comes after the jobs it depends on. Jobs named only as dependencies are jobs too. Among jobs that are ready at the same time, take the alphabetically first. A cycle raises `ShopError`. `topo_order({"b": ["a"], "c": []}) == ["a", "b", "c"]`.""",
        "code": '''import heapq
from shop.errors import ShopError


def topo_order(deps):
    jobs = set(deps) | {d for ds in deps.values() for d in ds}
    waiting = {j: set(deps.get(j, [])) for j in jobs}
    users = {j: [] for j in jobs}
    for j, ds in waiting.items():
        for d in ds:
            users[d].append(j)
    ready = [j for j, ds in waiting.items() if not ds]
    heapq.heapify(ready)
    order = []
    while ready:
        j = heapq.heappop(ready)
        order.append(j)
        for u in users[j]:
            waiting[u].discard(j)
            if not waiting[u]:
                heapq.heappush(ready, u)
    if len(order) != len(jobs):
        raise ShopError("dependency cycle")
    return order
''',
        "checks": '''@check
def scheduler_order():
    from shop.scheduler import topo_order
    assert topo_order({"b": ["a"], "c": []}) == ["a", "b", "c"]
    assert topo_order({"d": ["b", "c"], "b": ["a"], "c": ["a"]}) == ["a", "b", "c", "d"]
    assert topo_order({"z": [], "y": ["z"], "x": []}) == ["x", "z", "y"] and topo_order({}) == []

@check
def scheduler_cycle():
    from shop.scheduler import topo_order
    assert raises(ShopError, topo_order, {"a": ["b"], "b": ["a"]}) and raises(ShopError, topo_order, {"a": ["a"]})
''',
    },
    "ledger": {
        "spec": """### shop.ledger
- `Ledger()`: named accounts holding integer cents, all starting at 0 when first used.
- `post(account, cents)`: add (or, if negative, subtract) an amount; a post that would make the balance negative raises `ShopError` and changes nothing.
- `transfer(src, dst, cents)`: move a positive amount; `src == dst`, a non-positive amount or insufficient funds raises `ShopError` and changes nothing.
- `balance(account) -> int`.
- `history() -> list[tuple]`: every successful operation in order, as `("post", account, cents)` or `("transfer", src, dst, cents)`.""",
        "code": '''from shop.errors import ShopError


class Ledger:
    def __init__(self):
        self._bal, self._hist = {}, []

    def balance(self, account):
        return self._bal.get(account, 0)

    def post(self, account, cents):
        if self.balance(account) + cents < 0:
            raise ShopError("balance would go negative")
        self._bal[account] = self.balance(account) + cents
        self._hist.append(("post", account, cents))

    def transfer(self, src, dst, cents):
        if src == dst or cents <= 0:
            raise ShopError("invalid transfer")
        if self.balance(src) < cents:
            raise ShopError("insufficient funds")
        self._bal[src] = self.balance(src) - cents
        self._bal[dst] = self.balance(dst) + cents
        self._hist.append(("transfer", src, dst, cents))

    def history(self):
        return list(self._hist)
''',
        "checks": '''@check
def ledger_ops():
    from shop.ledger import Ledger
    l = Ledger(); l.post("a", 500); l.transfer("a", "b", 200); l.post("a", -300)
    assert (l.balance("a"), l.balance("b"), l.balance("c")) == (0, 200, 0)
    assert l.history() == [("post", "a", 500), ("transfer", "a", "b", 200), ("post", "a", -300)]

@check
def ledger_rejects():
    from shop.ledger import Ledger
    l = Ledger(); l.post("a", 100)
    assert raises(ShopError, l.post, "a", -101) and raises(ShopError, l.transfer, "a", "a", 10)
    assert raises(ShopError, l.transfer, "a", "b", 0) and raises(ShopError, l.transfer, "a", "b", 101)
    assert l.balance("a") == 100 and l.balance("b") == 0 and len(l.history()) == 1
''',
    },
    "textstats": {
        "spec": """### shop.textstats
- `summarize(text: str) -> dict`: `{"words": W, "sentences": S, "avg_word_length": A}`. A word is a maximal run of letters (A-Z, a-z). A sentence ends at each run of `.`, `!` or `?`; trailing text with at least one word and no terminator counts as one more sentence. `A` is the mean number of letters per word, rounded to 2 decimals (0.0 if there are no words).""",
        "code": '''import re


def summarize(text):
    words = re.findall(r"[A-Za-z]+", text)
    pieces = re.split(r"[.!?]+", text)
    sentences = len(pieces) - 1 + (1 if re.search(r"[A-Za-z]", pieces[-1]) else 0)
    avg = round(sum(len(w) for w in words) / len(words), 2) if words else 0.0
    return {"words": len(words), "sentences": sentences, "avg_word_length": avg}
''',
        "checks": '''@check
def textstats_summary():
    from shop.textstats import summarize
    assert summarize("Hi there. Bye!") == {"words": 3, "sentences": 2, "avg_word_length": 3.33}
    assert summarize("Wait... what?! no") == {"words": 3, "sentences": 3, "avg_word_length": 3.33}
    assert summarize("") == {"words": 0, "sentences": 0, "avg_word_length": 0.0}
    assert summarize("It's 42 o'clock.")["words"] == 4
''',
    },
}

# Checks that need two components; included only when both are in an instance.
INTEGRATION = [
    (("csvio", "query"), '''@check
def integration_csv_query():
    from shop.csvio import parse_csv
    from shop.query import select
    rows = parse_csv("name,qty\\nnut,5\\nbolt,12\\nwasher,5\\n")
    records = [dict(zip(rows[0], r)) for r in rows[1:]]
    assert [r["name"] for r in select(records, where={"qty": "5"}, order_by="name")] == ["nut", "washer"]
'''),
    (("money", "tax"), '''@check
def integration_money_tax():
    from shop.money import parse_money, format_money
    from shop.tax import apply_tax
    assert format_money(apply_tax(parse_money("$10.00"), 825)) == "$10.83"
'''),
    (("inventory", "ledger"), '''@check
def integration_inventory_ledger():
    from shop.inventory import Inventory
    from shop.ledger import Ledger
    inv, led = Inventory(), Ledger()
    inv.add("w", 1); led.post("till", 0)
    assert raises(ShopError, inv.remove, "w", 2) and raises(ShopError, led.transfer, "till", "bank", 1)
    assert inv.count("w") == 1 and led.history() == [("post", "till", 0)]
'''),
]
