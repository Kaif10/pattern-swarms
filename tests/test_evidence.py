"""The published SWE-bench scores must match the patches and official reports in evidence/swebench."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "swebench"


def _resolved(setup, task):
    return json.loads((EVIDENCE / setup / "reports" / f"{task}.json").read_text(encoding="utf-8"))[task]["resolved"]


EMPTY = {("single_agent_rerun", "matplotlib__matplotlib-22865")}  # ran out of turns; the official harness doesn't test it


def _rows():
    for name, folder, n in (("2026-12-26", "single_agent", 80), ("2026-12-29", "single_agent_rerun", 60)):
        rows = json.loads((ROOT / f"docs/results/grid-swebench-haiku45-{name}.json").read_text(encoding="utf-8"))["results"]
        assert len(rows) == n
        for r in rows:
            yield (folder if r["pattern"] == "single_agent" else r["pattern"]), r


def test_published_scores_match_the_evidence():
    for setup, r in _rows():
        task = r["instance"].removeprefix("swebench_verified-")
        if (setup, task) in EMPTY:
            assert r["score"] == 0
        else:
            assert float(_resolved(setup, task)) == r["score"], (setup, task)
        assert _resolved("gold", task) is True


def test_every_scored_task_has_its_patch():
    for setup in (d for d in EVIDENCE.iterdir() if d.is_dir() and d.name != "gold"):
        lines = (setup / "predictions.jsonl").read_text(encoding="utf-8").splitlines()
        patches = {p["instance_id"]: p["model_patch"] for p in map(json.loads, filter(None, lines))}
        empty = {t for t, p in patches.items() if not p.strip()}
        assert {(setup.name, t) for t in empty} <= EMPTY
        assert set(patches) - empty == {f.stem for f in (setup / "reports").glob("*.json")}
        assert len(patches) == 20


def test_the_published_claims_match_the_logs():
    p = subprocess.run([sys.executable, str(ROOT / "evidence" / "check_claims.py")], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout


def test_published_tau_scores_match_the_chats():
    grid = json.loads((ROOT / "docs/results/grid-haiku45-2026-12-16.json").read_text(encoding="utf-8"))
    rows = [r for r in grid["results"] if r["family"] == "tau_retail"]
    assert len(rows) == 60
    for r in rows:
        chat = ROOT / "evidence/tau_bench" / r["pattern"] / f"t{int(r['instance'][-2:])}.jsonl"
        assert json.loads(chat.read_text(encoding="utf-8").splitlines()[-1])["score"] == r["score"], chat
