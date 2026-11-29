"""Implement a module from a written spec; graded by hidden tests."""
from swarmbench.task import TaskInstance, run_checks

EXPR_PROMPT = """Create `solution.py` in the working directory exposing:

    evaluate(expr: str, variables: dict[str, float] | None = None) -> float

It evaluates an arithmetic expression and always returns a float. Requirements:
- Numbers: integers and decimals such as `3`, `2.5`, `.5`.
- Binary operators `+ - * /` with the usual precedence, and `**` which binds tighter than `* /` and is right-associative.
- Unary minus, which binds looser than `**` (so `-2 ** 2` is -4) and may be repeated or follow an operator (`--3`, `1 - -1`, `2 ** -1`).
- Parentheses, and arbitrary whitespace between tokens.
- Identifiers are looked up in `variables`.
- Function calls `min(a, b, ...)` and `max(a, b, ...)` with one or more arguments, and `abs(a)` with exactly one.
- Raise `ValueError` for any malformed expression (including an empty one), an unknown variable or an unknown function.
- Division by zero raises `ZeroDivisionError`.
- Do not use `eval`, `exec`, `compile` or the `ast` module.

Hidden tests will import `solution` and call `evaluate`. Your final message can be a one-line summary."""

EXPR_TESTS = r'''
import re
from solution import evaluate
E = ValueError

@check
def precedence(): assert evaluate("1 + 2 * 3") == 7 and evaluate("(1 + 2) * 3") == 9
@check
def left_assoc(): assert evaluate("10 - 4 - 3") == 3 and evaluate("16 / 4 / 2") == 2
@check
def power_right_assoc(): assert evaluate("2 ** 3 ** 2") == 512
@check
def power_over_mul(): assert evaluate("2 * 3 ** 2") == 18
@check
def unary_vs_power(): assert evaluate("-2 ** 2") == -4 and evaluate("2 ** -1") == 0.5
@check
def repeated_unary(): assert evaluate("--3") == 3 and evaluate("1 - -1") == 2 and evaluate("-(2 + 3)") == -5
@check
def decimals(): assert evaluate(".5 + 1.25") == 1.75 and evaluate("10 / 4") == 2.5
@check
def returns_float(): assert isinstance(evaluate("3"), float)
@check
def variables(): assert evaluate("x * (y + 1)", {"x": 3, "y": 4}) == 15 and evaluate("rate_2*2", {"rate_2": 1.5}) == 3
@check
def functions(): assert evaluate("max(1, min(5, 3), abs(-7))") == 7 and evaluate("min(4)") == 4
@check
def whitespace(): assert evaluate("  2*( 3+4 )  ") == 14
@check
def malformed():
    for bad in ["1 +", "(1", "1 2", "3 $ 4", "", "1 + * 2", "2 )", "max()", "abs(1, 2)"]:
        assert raises(E, evaluate, bad), bad
@check
def unknown_names(): assert raises(E, evaluate, "foo") and raises(E, evaluate, "bar(1)") and raises(E, evaluate, "x", {"y": 1})
@check
def zero_division(): assert raises(ZeroDivisionError, evaluate, "1 / (2 - 2)")
@check
def no_eval():
    src = open("solution.py", encoding="utf-8").read()
    assert not re.search(r"(?<![.\w])(eval|exec|compile)\s*\(", src) and not re.search(r"\bimport\s+ast\b|\bfrom\s+ast\b", src)
'''

EXPR_SOLUTION = r'''import re

_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z_]\w*)|(\*\*|[-+*/(),]))")
_FUNCS = {"min": min, "max": max, "abs": abs}


def evaluate(expr, variables=None):
    tokens, pos = [], 0
    text = expr.rstrip()
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise ValueError("bad character")
        tokens.append(("num", float(m.group(1))) if m.group(1) else ("id", m.group(2)) if m.group(2) else ("op", m.group(3)))
        pos = m.end()
    variables = variables or {}
    i = 0

    def peek():
        return tokens[i] if i < len(tokens) else ("end", None)

    def take(value=None):
        nonlocal i
        tok = peek()
        if tok[0] == "end" or (value is not None and tok != ("op", value)):
            raise ValueError("unexpected token")
        i += 1
        return tok

    def expression():
        v = term()
        while peek() in (("op", "+"), ("op", "-")):
            v = v + term() if take()[1] == "+" else v - term()
        return v

    def term():
        v = unary()
        while peek() in (("op", "*"), ("op", "/")):
            v = v * unary() if take()[1] == "*" else v / unary()
        return v

    def unary():
        if peek() == ("op", "-"):
            take()
            return -unary()
        v = atom()
        if peek() == ("op", "**"):
            take()
            v = v ** unary()
        return v

    def atom():
        kind, val = take()
        if kind == "num":
            return val
        if kind == "id":
            if peek() == ("op", "("):
                take()
                if val not in _FUNCS:
                    raise ValueError("unknown function")
                args = [expression()]
                while peek() == ("op", ","):
                    take()
                    args.append(expression())
                take(")")
                if val == "abs" and len(args) != 1:
                    raise ValueError("abs takes one argument")
                return float(_FUNCS[val](args) if val != "abs" else abs(args[0]))
            if val not in variables:
                raise ValueError("unknown variable")
            return float(variables[val])
        if val == "(":
            v = expression()
            take(")")
            return v
        raise ValueError("unexpected token")

    result = expression()
    if i != len(tokens):
        raise ValueError("trailing tokens")
    return float(result)
'''

INTERVAL_PROMPT = """Create `solution.py` in the working directory exposing a class `IntervalSet` that stores a set of
numbers as a union of half-open intervals [lo, hi).

- `add(lo, hi)`: add [lo, hi) to the set.
- `remove(lo, hi)`: remove [lo, hi) from the set, splitting stored intervals where needed.
- `contains(x) -> bool`: whether x is in the set (lo is included, hi is not).
- `intervals() -> list[tuple]`: the stored intervals as (lo, hi) tuples, sorted by lo, with overlapping
  *and touching* intervals merged (after `add(1, 2)` and `add(2, 3)` the result is `[(1, 3)]`).
- `total_length()`: the sum of hi - lo over the stored intervals.
- `add` and `remove` raise `ValueError` if lo > hi, and do nothing if lo == hi.
- Bounds may be ints or floats. `intervals()` returns a new list each call; mutating it must not affect the set.

Hidden tests will import `solution` and use `IntervalSet`. Your final message can be a one-line summary."""

INTERVAL_TESTS = r'''
from solution import IntervalSet

def make(*pairs):
    s = IntervalSet()
    for lo, hi in pairs:
        s.add(lo, hi)
    return s

@check
def empty(): s = IntervalSet(); assert s.intervals() == [] and s.total_length() == 0 and not s.contains(0)
@check
def sorted_disjoint(): assert make((5, 6), (1, 2)).intervals() == [(1, 2), (5, 6)]
@check
def merge_overlap(): assert make((1, 4), (3, 6)).intervals() == [(1, 6)]
@check
def merge_touching(): assert make((1, 2), (2, 3)).intervals() == [(1, 3)]
@check
def merge_bridging(): assert make((1, 2), (5, 6), (9, 10), (2, 9)).intervals() == [(1, 10)]
@check
def contained_add(): assert make((1, 10), (3, 4)).intervals() == [(1, 10)]
@check
def half_open(): s = make((1, 3)); assert s.contains(1) and s.contains(2.999) and not s.contains(3) and not s.contains(0.5)
@check
def remove_split():
    s = make((1, 10)); s.remove(3, 5); assert s.intervals() == [(1, 3), (5, 10)] and s.total_length() == 7
@check
def remove_edges():
    s = make((1, 4), (6, 9)); s.remove(3, 7); assert s.intervals() == [(1, 3), (7, 9)]
@check
def remove_whole_and_miss():
    s = make((1, 2), (4, 5)); s.remove(0, 3); s.remove(10, 20); assert s.intervals() == [(4, 5)]
@check
def remove_exact_boundary():
    s = make((1, 5)); s.remove(1, 5); assert s.intervals() == []
    s = make((1, 5)); s.remove(5, 8); s.remove(0, 1); assert s.intervals() == [(1, 5)]
@check
def empty_and_invalid():
    s = make((1, 2)); s.add(7, 7); s.remove(1, 1); assert s.intervals() == [(1, 2)]
    assert raises(ValueError, s.add, 3, 2) and raises(ValueError, s.remove, 3, 2)
@check
def floats(): s = make((0.5, 1.5), (1.25, 2.0)); assert s.intervals() == [(0.5, 2.0)] and abs(s.total_length() - 1.5) < 1e-9
@check
def returns_copy(): s = make((1, 2)); s.intervals().append((8, 9)); assert s.intervals() == [(1, 2)]
'''

INTERVAL_SOLUTION = '''class IntervalSet:
    def __init__(self):
        self._iv = []

    def add(self, lo, hi):
        if lo > hi:
            raise ValueError("lo > hi")
        if lo == hi:
            return
        out = []
        for a, b in self._iv:
            if b < lo or a > hi:
                out.append((a, b))
            else:
                lo, hi = min(lo, a), max(hi, b)
        out.append((lo, hi))
        self._iv = sorted(out)

    def remove(self, lo, hi):
        if lo > hi:
            raise ValueError("lo > hi")
        out = []
        for a, b in self._iv:
            if b <= lo or a >= hi:
                out.append((a, b))
                continue
            if a < lo:
                out.append((a, lo))
            if b > hi:
                out.append((hi, b))
        self._iv = out

    def contains(self, x):
        return any(a <= x < b for a, b in self._iv)

    def intervals(self):
        return list(self._iv)

    def total_length(self):
        return sum(b - a for a, b in self._iv)
'''

SPECS = [
    ("expr", EXPR_PROMPT, EXPR_TESTS, EXPR_SOLUTION),
    ("intervals", INTERVAL_PROMPT, INTERVAL_TESTS, INTERVAL_SOLUTION),
]


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    name, prompt, tests, solution = SPECS[seed % len(SPECS)]

    def reference(ws):
        (ws / "solution.py").write_text(solution, encoding="utf-8")
        return "done"

    return TaskInstance(
        id=f"code_impl-{name}-s{seed}-d{difficulty}", family="code_impl", prompt=prompt, files={},
        grade=lambda answer, ws: run_checks(ws, tests), reference=reference,
    )
