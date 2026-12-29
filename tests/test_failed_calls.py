"""A model call that fails (for example at a usage limit) makes the whole run invalid, wherever it happens."""
import importlib.util
from pathlib import Path

import pytest

from swarmbench.core import Config
from swarmbench.llm import LLMResponse, ModelCallFailed, ToolCall, Usage
from swarmbench.runner import run_one
from swarmbench.task import Grade, TaskInstance

ROOT = Path(__file__).parents[1]


class LimitInTeammate:
    """The lead spawns one teammate; the teammate's first model call hits the limit."""
    def __init__(self):
        self.lead_calls = 0

    def complete(self, *, system, **kw):
        if "You are the lead" not in system:
            raise ModelCallFailed("You've hit your limit")
        self.lead_calls += 1
        calls = [ToolCall("c1", "spawn_teammate", {"name": "a", "prompt": "go"})] if self.lead_calls == 1 else []
        return LLMResponse(raw_content=[{"type": "text", "text": "ok"}], text="ok", tool_calls=calls,
                           stop_reason="tool_use" if calls else "end_turn", usage=Usage(1, 1, 0, 0), model="m", extra={"cost": 0.0})


def test_a_limit_hit_by_a_teammate_is_never_scored(tmp_path):
    spec = importlib.util.spec_from_file_location("agent_teams", ROOT / "patterns/agent_teams/pattern.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    inst = TaskInstance("t", "f", "do it", {}, lambda a, r: Grade(1.0, ""), lambda d: "")
    row = run_one("agent_teams", mod.run, inst, LimitInTeammate(), Config(model="m"), tmp_path)
    assert row["status"] != "ok" and "hit your" in row["status"]
