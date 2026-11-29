"""Task instances and grading helpers. Graders are deterministic: no LLM judges."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class Grade:
    score: float  # 0..1
    detail: str = ""


@dataclass
class TaskInstance:
    id: str
    family: str
    prompt: str
    files: dict[str, str]  # initial workspace contents
    grade: Callable[[str, Path], Grade]  # (final answer text, workspace dir) -> Grade
    reference: Callable[[Path], str]  # oracle: may write files into the dir; returns an answer scoring 1.0


def extract_json(text: str) -> dict | None:
    """Last top-level JSON object found in the text."""
    dec = json.JSONDecoder()
    found, i = None, 0
    while (i := text.find("{", i)) != -1:
        try:
            value, end = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(value, dict):
            found = value
        i = end
    return found


def score_answers(answer: str, expected: dict, tol: float = 0.01) -> Grade:
    """Fraction of expected keys matched in the answer's JSON object."""
    got = extract_json(answer) or {}
    wrong = []
    for key, want in expected.items():
        have = got.get(key)
        if isinstance(want, (int, float)):
            try:
                ok = abs(float(have) - want) <= tol
            except (TypeError, ValueError):
                ok = False
        else:
            ok = isinstance(have, str) and have.strip().casefold() == str(want).casefold()
        if not ok:
            wrong.append(key)
    n = len(expected)
    return Grade((n - len(wrong)) / n, f"{n - len(wrong)}/{n} correct" + (f"; wrong: {wrong}" if wrong else ""))


_HARNESS = '''
import sys, json
sys.path.insert(0, __WS__)
_tests = []
def check(fn):
    _tests.append(fn)
    return fn
def raises(exc, fn, *args):
    try:
        fn(*args)
    except exc:
        return True
    except Exception:
        return False
    return False
__CODE__
_failed = []
for _t in _tests:
    try:
        _t()
    except BaseException:
        _failed.append(_t.__name__)
print("\\n@@RESULT " + json.dumps({"total": len(_tests), "failed": _failed}))
'''


def run_checks(ws: Path, test_code: str, timeout: int = 120) -> Grade:
    """Run hidden tests (functions decorated with @check) against code in the workspace."""
    script = _HARNESS.replace("__WS__", repr(str(ws))).replace("__CODE__", test_code)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "hidden_tests.py"
        path.write_text(script, encoding="utf-8")
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            r = subprocess.run([sys.executable, str(path)], cwd=ws, env=env, timeout=timeout,
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return Grade(0.0, "hidden tests timed out")
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("@@RESULT ")]
    if not lines:
        return Grade(0.0, "hidden tests crashed: " + r.stderr.strip()[-300:])
    res = json.loads(lines[-1][len("@@RESULT "):])
    passed = res["total"] - len(res["failed"])
    return Grade(passed / res["total"], f"{passed}/{res['total']} tests passed" + (f"; failed: {res['failed']}" if res["failed"] else ""))
