"""swarmbench publish: tables come from the raw data, re-runs replace what they repeat, prose is untouched."""
import json
from pathlib import Path

from swarmbench import registry
from swarmbench.publish import load_runs, publish, render, summarise, table


def _repo(tmp_path, rows_a, rows_b=None):
    (tmp_path / "docs" / "results").mkdir(parents=True)
    (tmp_path / "patterns" / "single_agent").mkdir(parents=True)
    (tmp_path / "patterns" / "swarm").mkdir(parents=True)
    files = ["a.jsonl"] + (["b.jsonl"] if rows_b else [])
    (tmp_path / "docs/results/a.jsonl").write_text("\n".join(json.dumps(r) for r in rows_a), encoding="utf-8")
    if rows_b:
        (tmp_path / "docs/results/b.jsonl").write_text("\n".join(json.dumps(r) for r in rows_b), encoding="utf-8")
    (tmp_path / "docs/results/runs.json").write_text(json.dumps([{"id": "r1", "title": "Run 1", "models": "m", "files": files}]), encoding="utf-8")
    (tmp_path / "README.md").write_text("intro\n<!-- publish:table r1 compact -->\nstale\n<!-- /publish -->\noutro\n", encoding="utf-8")
    for p in ("single_agent", "swarm"):
        (tmp_path / "patterns" / p / "README.md").write_text("x\n<!-- publish:pattern -->\n<!-- /publish -->\ny\n", encoding="utf-8")
    return tmp_path


ROWS = [
    {"pattern": "single_agent", "family": "f", "instance": "f-1", "score": 0.5, "tokens": 100},
    {"pattern": "swarm", "family": "f", "instance": "f-1", "score": 1.0, "tokens": 400},
    {"pattern": "swarm", "family": "g", "instance": "g-1", "score": 0.0, "tokens": 50, "status": "session_cap_reached"},
]


def test_publish_writes_tables_and_keeps_prose(tmp_path):
    root = _repo(tmp_path, ROWS)
    assert publish(root, check=True)  # stale before
    publish(root)
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("intro\n") and readme.endswith("outro\n") and "stale" not in readme
    assert "| [swarm](patterns/swarm/README.md) | 1.00 | 1.00 | 4.0× |" in readme
    assert "g" not in readme.split("<!-- publish")[1].split("|---")[0].split("|")  # capped row dropped: no g column
    assert "f 1.00, 4.0× the single agent's tokens" in (root / "patterns/swarm/README.md").read_text(encoding="utf-8").replace(";", ",")
    assert publish(root, check=True) == []  # idempotent


def test_rerun_replaces_the_attempt_it_repeats(tmp_path):
    rerun = [{"pattern": "swarm", "family": "g", "instance": "g-1", "score": 0.9, "tokens": 80}]
    root = _repo(tmp_path, ROWS + [{"pattern": "swarm", "family": "f", "instance": "f-1", "score": 0.0, "superseded": True}], rerun)
    fams, rows = summarise(load_runs(root / "docs" / "results")[0]["rows"])
    swarm = next(t for t in rows if t["pattern"] == "swarm")
    assert fams == ["f", "g"] and swarm["families"] == {"f": 1.0, "g": 0.9}


def test_repo_tables_are_up_to_date():
    stale = publish(registry.root(), check=True)
    assert stale == [], f"run `uv run swarmbench publish`: {[str(p) for p in stale]}"
