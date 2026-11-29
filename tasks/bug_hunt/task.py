"""Find and fix injected bugs in a small multi-file package; graded by hidden tests."""
import random

from swarmbench.task import TaskInstance, run_checks

FILES = {
    "ledger/__init__.py": "",
    "ledger/money.py": '''from decimal import Decimal, ROUND_HALF_UP


def to_cents(amount: str) -> int:
    return int((Decimal(amount) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def split(total_cents: int, parts: int) -> list[int]:
    if parts <= 0:
        raise ValueError("parts must be positive")
    base, extra = divmod(total_cents, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
''',
    "ledger/accounts.py": '''class InsufficientFunds(Exception):
    pass


class Ledger:
    def __init__(self):
        self.balances = {}
        self.history = []

    def open(self, name, initial_cents=0):
        if name in self.balances:
            raise ValueError(f"account exists: {name}")
        if initial_cents < 0:
            raise ValueError("negative opening balance")
        self.balances[name] = initial_cents

    def deposit(self, name, cents):
        if cents <= 0:
            raise ValueError("deposit must be positive")
        self.balances[name] += cents
        self.history.append(("deposit", name, cents))

    def withdraw(self, name, cents):
        if cents <= 0:
            raise ValueError("withdrawal must be positive")
        if cents > self.balances[name]:
            raise InsufficientFunds(name)
        self.balances[name] -= cents
        self.history.append(("withdraw", name, cents))

    def transfer(self, src, dst, cents):
        if src == dst:
            raise ValueError("cannot transfer to the same account")
        if cents <= 0:
            raise ValueError("transfer must be positive")
        if dst not in self.balances:
            raise KeyError(dst)
        if cents > self.balances[src]:
            raise InsufficientFunds(src)
        self.balances[src] -= cents
        self.balances[dst] += cents
        self.history.append(("transfer", src, dst, cents))
''',
    "ledger/report.py": '''from .money import split


def top_accounts(ledger, n):
    return sorted(ledger.balances.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def total(ledger):
    return sum(ledger.balances.values())


def distribute(ledger, pool_cents):
    names = sorted(ledger.balances)
    for name, share in zip(names, split(pool_cents, len(names))):
        if share > 0:
            ledger.deposit(name, share)
''',
}

SPEC = """# ledger: specification

All amounts are integer cents.

## ledger.money
- `to_cents(amount: str) -> int`: parse a decimal string such as "12.345" into cents, rounding half up ("1.005" -> 101).
- `split(total_cents, parts) -> list[int]`: split into `parts` shares that sum exactly to the total. Shares differ by at
  most one cent and the earliest shares get the extra cents (`split(100, 3) == [34, 33, 33]`). `parts <= 0` raises ValueError.

## ledger.accounts
- `Ledger.open(name, initial_cents=0)`: ValueError if the account exists or the balance is negative.
- `deposit(name, cents)`: cents must be positive (else ValueError). Appends `("deposit", name, cents)` to `history`.
- `withdraw(name, cents)`: cents must be positive. An account may be emptied exactly; withdrawing more than the
  balance raises `InsufficientFunds`. Appends `("withdraw", name, cents)`.
- `transfer(src, dst, cents)`: ValueError if src == dst or cents is not positive; KeyError if dst does not exist;
  `InsufficientFunds` if src cannot cover it. A failed transfer leaves every balance and the history unchanged.
  On success appends a single `("transfer", src, dst, cents)` entry.

## ledger.report
- `top_accounts(ledger, n)`: the n largest balances as `(name, cents)` pairs, largest first, ties broken by name ascending.
- `total(ledger)`: sum of all balances.
- `distribute(ledger, pool_cents)`: split the pool across all accounts using `split`, assigning shares in ascending
  name order (so the alphabetically first names get the extra cents), depositing each non-zero share.
"""

# (file, correct snippet, buggy snippet)
MUTATIONS = [
    ("ledger/money.py", '.quantize(Decimal("1"), rounding=ROUND_HALF_UP)', ""),
    ("ledger/money.py", "i < extra", "i <= extra"),
    ("ledger/accounts.py", "if cents > self.balances[name]:", "if cents >= self.balances[name]:"),
    ("ledger/accounts.py", "self.balances[dst] += cents", "self.balances[dst] = cents"),
    ("ledger/accounts.py", '("deposit", name, cents)', '("deposit", cents, name)'),
    ("ledger/accounts.py", "        if dst not in self.balances:\n            raise KeyError(dst)\n", ""),
    ("ledger/report.py", "key=lambda kv: (-kv[1], kv[0]))[:n]", "key=lambda kv: (kv[1], kv[0]), reverse=True)[:n]"),
    ("ledger/report.py", "names = sorted(ledger.balances)", "names = list(ledger.balances)"),
]

TESTS = r'''
from ledger.money import to_cents, split
from ledger.accounts import Ledger, InsufficientFunds
from ledger.report import top_accounts, total, distribute

def ledger(**accounts):
    l = Ledger()
    for name, cents in accounts.items():
        l.open(name, cents)
    return l

@check
def rounding(): assert to_cents("1.005") == 101 and to_cents("2.50") == 250 and to_cents("0.994") == 99 and to_cents("7") == 700
@check
def split_sums(): assert split(100, 3) == [34, 33, 33] and split(7, 7) == [1] * 7 and split(5, 2) == [3, 2] and split(9, 3) == [3, 3, 3]
@check
def split_invalid(): assert raises(ValueError, split, 10, 0)
@check
def open_rules(): l = ledger(a=5); assert raises(ValueError, l.open, "a") and raises(ValueError, l.open, "b", -1)
@check
def deposit_history():
    l = ledger(a=0); l.deposit("a", 40); assert l.balances["a"] == 40 and l.history == [("deposit", "a", 40)]
    assert raises(ValueError, l.deposit, "a", 0)
@check
def withdraw_all():
    l = ledger(a=50); l.withdraw("a", 50); assert l.balances["a"] == 0 and l.history == [("withdraw", "a", 50)]
@check
def withdraw_too_much(): l = ledger(a=50); assert raises(InsufficientFunds, l.withdraw, "a", 51) and l.balances["a"] == 50
@check
def transfer_ok():
    l = ledger(a=100, b=30); l.transfer("a", "b", 100)
    assert l.balances == {"a": 0, "b": 130} and l.history == [("transfer", "a", "b", 100)]
@check
def transfer_rejects():
    l = ledger(a=100, b=30)
    assert raises(ValueError, l.transfer, "a", "a", 1) and raises(ValueError, l.transfer, "a", "b", 0)
    assert raises(InsufficientFunds, l.transfer, "a", "b", 101)
    assert l.balances == {"a": 100, "b": 30} and l.history == []
@check
def transfer_unknown_dst_is_atomic():
    l = ledger(a=100); assert raises(KeyError, l.transfer, "a", "zzz", 10) and l.balances == {"a": 100} and l.history == []
@check
def top_ties(): assert top_accounts(ledger(zed=5, amy=9, bob=5, cat=5), 3) == [("amy", 9), ("bob", 5), ("cat", 5)]
@check
def totals(): assert total(ledger(a=1, b=2, c=3)) == 6
@check
def distribute_order():
    l = ledger(zed=0, amy=0, bob=0); distribute(l, 100)
    assert l.balances == {"zed": 33, "amy": 34, "bob": 33} and total(l) == 100
@check
def distribute_small_pool():
    l = ledger(b=0, a=0, c=0); distribute(l, 1); assert l.balances == {"b": 0, "a": 1, "c": 0} and len(l.history) == 1
'''

PROMPT = """The `ledger` package in the working directory was written to the specification in `SPEC.md`, but it contains
{n} bugs (each a small deviation from the specification). Find and fix all of them without changing the public
interface. Hidden tests derived from `SPEC.md` will be run against the package. Your final message should list
the bugs you fixed."""


def mutated_files(indices) -> dict[str, str]:
    files = dict(FILES)
    for i in indices:
        path, good, bad = MUTATIONS[i]
        assert good in files[path], f"mutation {i} does not apply"
        files[path] = files[path].replace(good, bad, 1)
    return files


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"bug_hunt-{seed}-{difficulty}")
    n = min(2 * difficulty, len(MUTATIONS))
    files = mutated_files(rng.sample(range(len(MUTATIONS)), n))
    files["SPEC.md"] = SPEC

    def reference(ws):
        for rel, content in FILES.items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(content, encoding="utf-8")
        return "fixed"

    return TaskInstance(
        id=f"bug_hunt-s{seed}-d{difficulty}", family="bug_hunt", prompt=PROMPT.format(n=n), files=files,
        grade=lambda answer, ws: run_checks(ws, TESTS), reference=reference,
    )
