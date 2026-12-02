"""Many independent bugs across a package of unrelated modules, with a visible test suite; graded by hidden tests.

Aimed at Carlini's claim for leaderless parallel agents: they make progress when a test suite shows many
independent failures that different agents can take on. The prompt does not mention splitting work.
"""
import random
from pathlib import Path

from swarmbench.task import TaskInstance, run_checks

HERE = Path(__file__).parent
MODULES = ["textutil", "numutil", "roman", "rle", "stats", "calendar_util", "matrix", "lru"]
FILES = {f"toolkit/{m}.py": (HERE / "toolkit" / f"{m}.py").read_text(encoding="utf-8") for m in MODULES}
FILES["toolkit/__init__.py"] = ""
SPEC = (HERE / "SPEC.md").read_text(encoding="utf-8")
VISIBLE_TESTS = (HERE / "visible_tests" / "test_toolkit.py").read_text(encoding="utf-8")
HIDDEN = (HERE / "hidden_checks.py").read_text(encoding="utf-8")

# (file, correct snippet, buggy snippet). Each snippet occurs exactly once in the correct source, and no two
# mutations of one file overlap, so any subset can be applied together (checked in tests/test_many_bugs.py).
MUTATIONS = [
    ("toolkit/textutil.py", 'return "-".join(words)', 'return "_".join(words)'),
    ("toolkit/textutil.py", "len(line) + 1 + len(word) <= width", "len(line) + len(word) <= width"),
    ("toolkit/textutil.py", "r\"[a-z']+\"", 'r"[a-z]+"'),
    ("toolkit/textutil.py", "if width < 1:", "if width < 0:"),
    ("toolkit/numutil.py", "return max(lo, min(x, hi))", "return min(lo, max(x, hi))"),
    ("toolkit/numutil.py", "a, b = abs(a), abs(b)", "a, b = a, b"),
    ("toolkit/numutil.py", "return abs(a * b) // gcd(a, b)", "return a * b // gcd(a, b)"),
    ("toolkit/numutil.py", "while i * i <= n:", "while i * i < n:"),
    ("toolkit/numutil.py", "if n < 2:", "if n < 1:"),
    ("toolkit/roman.py", '(900, "CM"), ', ""),
    ("toolkit/roman.py", "not 1 <= n <= 3999", "not 1 <= n <= 4000"),
    ("toolkit/roman.py", "while n >= value:", "while n > value:"),
    ("toolkit/roman.py", "if rest or to_roman(n) != s.upper():", "if rest:"),
    ("toolkit/rle.py", 'out.append(f"{j - i}{s[i]}")', 'out.append(f"{j - i - 1}{s[i]}")'),
    ("toolkit/rle.py", "            count += ch", "            count = ch"),
    ("toolkit/rle.py", '    if count:\n        raise ValueError("dangling count")\n', ""),
    ("toolkit/stats.py", "return sum(xs) / len(xs)", "return sum(xs) // len(xs)"),
    ("toolkit/stats.py", "s = sorted(xs)", "s = list(xs)"),
    ("toolkit/stats.py", "return (s[mid - 1] + s[mid]) / 2", "return (s[mid] + s[mid + 1]) / 2"),
    ("toolkit/stats.py", "return min(x for x, c in counts.items() if c == best)", "return max(x for x, c in counts.items() if c == best)"),
    ("toolkit/calendar_util.py", "(year % 100 != 0 or year % 400 == 0)", "(year % 100 != 0)"),
    ("toolkit/calendar_util.py", "if month == 2 and is_leap(year):", "if month == 2:"),
    ("toolkit/calendar_util.py", "for m in range(1, month)) + day", "for m in range(1, month + 1)) + day"),
    ("toolkit/calendar_util.py", "if not 1 <= day <= days_in_month(year, month):", "if not 1 <= day <= 31:"),
    ("toolkit/matrix.py", "1 if i == j else 0", "1 if i <= j else 0"),
    ("toolkit/matrix.py", "zip(*m)", "m"),
    ("toolkit/matrix.py", "len(a[0]) != len(b)", "len(a) != len(b)"),
    ("toolkit/matrix.py", "a[i][k] * b[k][j]", "a[i][k] * b[j][k]"),
    ("toolkit/lru.py", "        self._data.move_to_end(key)\n        return self._data[key]", "        return self._data[key]"),
    ("toolkit/lru.py", "            self._data.popitem(last=False)", "            self._data.popitem(last=True)"),
    ("toolkit/lru.py", "if len(self._data) > self.capacity:", "if len(self._data) >= self.capacity:"),
    ("toolkit/lru.py", "        if key in self._data:\n            self._data.move_to_end(key)\n        self._data[key] = value",
     "        self._data[key] = value"),
]
BUGS_BY_DIFFICULTY = {1: 4, 2: 10, 3: 20}

PROMPT = """The `toolkit` package in the working directory was written to the specification in `SPEC.md`, but it contains
{n} bugs, each a small deviation from the specification. The modules are independent of each other. A test suite
is in `tests/` (run `python -m unittest discover -s tests` from the working directory); it does not cover everything.
Find and fix all {n} bugs without changing the public interface. Hidden tests derived from `SPEC.md`, more thorough than
the visible ones, will be run against the package. Your final message should list the bugs you fixed."""


def mutated_files(indices) -> dict[str, str]:
    files = dict(FILES)
    for i in indices:
        path, good, bad = MUTATIONS[i]
        assert files[path].count(good) == 1, f"mutation {i} does not apply"
        files[path] = files[path].replace(good, bad)
    return files


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"many_bugs-{seed}-{difficulty}")
    n = BUGS_BY_DIFFICULTY.get(difficulty, 20)
    chosen = sorted(rng.sample(range(len(MUTATIONS)), n))
    files = mutated_files(chosen)
    files["SPEC.md"] = SPEC
    files["tests/test_toolkit.py"] = VISIBLE_TESTS

    def reference(ws):
        for rel, content in FILES.items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(content, encoding="utf-8")
        return "fixed"

    return TaskInstance(
        id=f"many_bugs-s{seed}-d{difficulty}", family="many_bugs", prompt=PROMPT.format(n=n), files=files,
        grade=lambda answer, ws: run_checks(ws, HIDDEN), reference=reference,
    )
