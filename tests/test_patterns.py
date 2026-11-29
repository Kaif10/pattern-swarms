"""Every pattern must run end to end on every task family with the offline FakeLLM."""
import pytest

from swarmbench import Config, registry
from swarmbench.core import Context
from swarmbench.llm import FakeLLM, Usage
from swarmbench.report import leaderboard
from swarmbench.runner import run_matrix, run_one
from swarmbench.workspace import Workspace

PATTERNS = registry.patterns()
FAMILIES = registry.tasks()


@pytest.mark.parametrize("pattern", list(PATTERNS))
@pytest.mark.parametrize("family", list(FAMILIES))
def test_pattern_runs(pattern, family, tmp_path):
    row = run_one(pattern, PATTERNS[pattern], FAMILIES[family](0, 1), FakeLLM(), Config(), tmp_path)
    assert row["status"] == "ok", row
    assert row["llm_calls"] >= 1 and 0.0 <= row["score"] <= 1.0
    assert (tmp_path / pattern / f"{row['instance']}_r0" / "trace.jsonl").exists()


def test_budget_is_enforced(tmp_path):
    row = run_one("tournament_evolution", PATTERNS["tournament_evolution"], FAMILIES["logic_grid"](0, 1), FakeLLM(), Config(budget_tokens=1), tmp_path)
    assert row["status"] == "budget_exceeded" and row["llm_calls"] <= 4


def test_every_agent_gets_the_same_model(tmp_path):
    seen = set()

    class Spy(FakeLLM):
        def complete(self, **kw):
            seen.add((kw["model"], kw["effort"]))
            return super().complete(**kw)

    for name, fn in PATTERNS.items():
        run_one(name, fn, FAMILIES["logic_grid"](0, 1), Spy(), Config(model="m", effort="low"), tmp_path)
    assert seen == {("m", "low")}


def test_matrix_and_leaderboard(tmp_path):
    two = {k: PATTERNS[k] for k in ("single_agent", "dual_ledger")}
    rows = run_matrix(two, [FAMILIES["logic_grid"](0, 1), FAMILIES["scheduling"](0, 1)], FakeLLM(), Config(), tmp_path, repeats=2, jobs=2)
    assert len(rows) == 8
    board = leaderboard(rows)
    assert "single_agent" in board and "dual_ledger" in board


def test_workspace_fork_is_isolated_and_escape_is_blocked(tmp_path):
    ws = Workspace(tmp_path / "ws")
    ws.root.mkdir()
    ws.write("a.txt", "one")
    fork = ws.fork("x")
    fork.write("a.txt", "two")
    assert ws.read("a.txt") == "one"
    ws.adopt(fork)
    assert ws.read("a.txt") == "two"
    with pytest.raises(ValueError):
        ws.write("../outside.txt", "no")
