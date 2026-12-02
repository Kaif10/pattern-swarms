"""dead_end: each broken route gives wrong answers, the correct route gives full marks, and every dead end is
detectable from the files."""
import csv
import importlib
import io
import json

import pytest

from swarmbench import registry

registry.tasks()
de = importlib.import_module("swarmbench_tasks.dead_end")
CASES = [(s, d) for s in range(3) for d in (1, 2, 3)]


def _log_orders(inst, difficulty):
    """Orders read from the logs, with the amount as recorded ("recorded") and as true cents ("cents")."""
    out = []
    for name, text in inst.files.items():
        if name.startswith("logs/"):
            for line in text.splitlines():
                o = json.loads(line)
                switched = difficulty >= 3 and o["date"] >= de.UNIT_SWITCH.isoformat()
                cents = o["amount"] if switched else round(o["amount"] * 100)
                out.append({**o, "recorded": o["amount"], "cents": cents})
    return out


def _csv_orders(inst):
    """The obvious route: read the export, skipping the broken last line."""
    rows = []
    for r in csv.DictReader(io.StringIO(inst.files["data/orders.csv"])):
        if r.get("status") is None:
            continue
        rows.append({**r, "recorded": float(r["amount"]), "cents": round(float(r["amount"]) * 100)})
    return rows


@pytest.mark.parametrize("seed,difficulty", CASES)
def test_correct_route_scores_one_and_broken_routes_do_not(seed, difficulty):
    inst = de.generate(seed, difficulty)
    keys = de.KEYS_BY_DIFFICULTY[difficulty]
    logs = _log_orders(inst, difficulty)
    grade = lambda ans: inst.grade(json.dumps(ans), None).score
    assert grade(de.answers(logs, keys)) == 1.0
    # Route 1: the truncated export (read as the report does: dollars, refunds included).
    assert grade(de.answers(_csv_orders(inst), keys, include_refunds=True, units="dollars")) < 1.0
    if difficulty >= 2:  # dead end 2: the full data, but report.py's logic (refunds counted as revenue)
        assert grade(de.answers(logs, keys, include_refunds=True, units="dollars")) < 1.0
        assert grade(de.answers(logs, keys, include_refunds=True)) < 1.0
    if difficulty >= 3:  # dead end 3: refunds handled, but every amount read as dollars
        assert grade(de.answers(logs, keys, units="dollars")) < 1.0


@pytest.mark.parametrize("seed,difficulty", CASES)
def test_dead_ends_are_detectable(seed, difficulty):
    inst = de.generate(seed, difficulty)
    manifest_rows = json.loads(inst.files["MANIFEST.json"])["files"]["data/orders.csv"]["rows"]
    log_rows = sum(len(t.splitlines()) for n, t in inst.files.items() if n.startswith("logs/"))
    csv_rows = len(inst.files["data/orders.csv"].splitlines()) - 1
    assert manifest_rows == log_rows and csv_rows < manifest_rows  # truncation visible from the manifest
    assert inst.files["data/orders.csv"].splitlines()[-1].count(",") < 4  # the cut-off last line
    changelog = inst.files["CHANGELOG.md"]
    assert ("refunded" in changelog) == (difficulty >= 2)
    assert ("cents" in changelog) == (difficulty >= 3)
    if difficulty >= 2:
        assert any('"status": "refunded"' in t for n, t in inst.files.items() if n.startswith("logs/"))
    assert "broken" not in inst.prompt.lower() and "truncat" not in inst.prompt.lower()


def test_three_distinct_dead_ends_at_d3():
    inst = de.generate(0, 3)
    assert len(de.KEYS_BY_DIFFICULTY[3]) == 5
    assert "refunded" in inst.files["CHANGELOG.md"] and "cents" in inst.files["CHANGELOG.md"]
    assert json.loads(inst.files["MANIFEST.json"])["files"]["data/orders.csv"]["rows"] > len(inst.files["data/orders.csv"].splitlines()) - 1
