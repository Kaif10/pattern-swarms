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
    _check(pattern, family, True, tmp_path)


@pytest.mark.parametrize("pattern", list(PATTERNS))
@pytest.mark.parametrize("family", list(FAMILIES))
def test_pattern_runs_when_every_check_fails(pattern, family, tmp_path):
    """Every boolean the model returns is False: reviewers reject, judges never say done, nothing passes.
    Every loop must hit its cap and the pattern must still return."""
    _check(pattern, family, False, tmp_path)


def test_end_turn_stops_the_loop_after_the_tool_result(tmp_path):
    from swarmbench import Tool, obj
    ws = Workspace(tmp_path / "ws")
    ws.root.mkdir()
    ctx = Context(FakeLLM(), Config(), ws)
    holder = {}
    agent = ctx.agent("a", "sys", tools=[Tool("stop", "Stop.", obj(), lambda a: (holder["agent"].end_turn(), "stopping")[1])])
    holder["agent"] = agent
    agent.run("go")
    assert ctx.calls == 1 and agent.messages[-1]["role"] == "user"  # ended on the tool result, no second model call


def _check(pattern, family, boolean, tmp_path):
    row = run_one(pattern, PATTERNS[pattern], FAMILIES[family](0, 1), FakeLLM(boolean=boolean), Config(), tmp_path)
    assert row["status"] == "ok", row
    assert row["llm_calls"] >= 1 and 0.0 <= row["score"] <= 1.0
    assert (tmp_path / pattern / f"{row['instance']}_r0" / "trace.jsonl").exists()


def test_budget_is_enforced(tmp_path):
    row = run_one("tournament_evolution", PATTERNS["tournament_evolution"], FAMILIES["logic_grid"](0, 1), FakeLLM(), Config(budget_tokens=1), tmp_path)
    assert row["status"] == "budget_exceeded" and row["llm_calls"] <= 4


def test_co_scientist_supervisor_is_told_not_to_solve_the_task(tmp_path):
    """Its output reaches every later agent, so an answer in it would decide the tournament before it starts."""
    calls = []

    class Spy(FakeLLM):
        def complete(self, **kw):
            calls.append(kw)
            return super().complete(**kw)

    run_one("tournament_evolution", PATTERNS["tournament_evolution"], FAMILIES["logic_grid"](0, 1), Spy(), Config(), tmp_path)
    assert "Do not solve it" in calls[0]["system"]
    assert "do not solve it" in str(calls[0]["messages"])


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
