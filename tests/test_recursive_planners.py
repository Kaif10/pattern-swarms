"""Control flow of recursive_planners that the generic FakeLLM run does not pin down."""
import pytest

from swarmbench import Config, registry
from swarmbench.core import Context
from swarmbench.gitrepo import SharedRepo
from swarmbench.llm import LLMResponse, ToolCall, Usage
from swarmbench.workspace import Workspace

RUN = registry.patterns()["recursive_planners"]


def _text(m):
    return m["content"] if isinstance(m["content"], str) else ""


class Script:
    """Answers each call with script(role, prompts, n_calls) -> text or [(tool, input), ...]; role from the system prompt."""

    def __init__(self, script):
        self.script, self.seen = script, []

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        role = "planner" if system.startswith("You are a planner") else "worker"
        prompts = [_text(m) for m in messages if m["role"] == "user" and _text(m)]
        last_is_results = not _text(messages[-1])
        self.seen.append((role, prompts, {t["name"] for t in tools or []}))
        out = self.script(role, prompts, last_is_results)
        if isinstance(out, str):
            return LLMResponse([{"type": "text", "text": out}], out, [], "end_turn", Usage(1, 1), model)
        calls = [ToolCall(f"c{len(self.seen)}_{i}", n, a) for i, (n, a) in enumerate(out)]
        raw = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        return LLMResponse(raw, "", calls, "tool_use", Usage(1, 1), model)


def _ctx(tmp_path, llm):
    ws = Workspace(tmp_path / "ws")
    ws.root.mkdir()
    ws.write("a.txt", "one\n")
    return Context(llm, Config(max_parallel=2), ws)


def test_handoff_wakes_the_planner_which_can_plan_again(tmp_path):
    def script(role, prompts, after_tools):
        if role == "worker":
            step = "first" if "FIRST" in prompts[0] else "second"
            return f"handoff {step}" if after_tools else [("write_file", {"path": f"{step}.txt", "content": step}),
                                                           ("git_push", {"message": step})]
        if after_tools:
            return "waiting"
        if len(prompts) == 1:
            return [("create_task", {"description": "FIRST"})]
        if "handoff first" in prompts[-1]:
            return [("create_task", {"description": "SECOND"})]
        return "ANSWER" if "final answer" in prompts[-1] else "all done"

    llm = Script(script)
    ctx = _ctx(tmp_path, llm)
    assert RUN("SECRET GOAL", ctx) == "ANSWER"
    assert ctx.workspace.list() == ["a.txt", "first.txt", "second.txt"]
    workers = [s for s in llm.seen if s[0] == "worker"]
    assert workers and all("SECRET GOAL" not in p for _, prompts, _ in workers for p in prompts)
    planners = [s for s in llm.seen if s[0] == "planner"]
    assert all(not names & {"write_file", "run_python", "git_push"} for _, _, names in planners)


def test_subplanner_receives_its_own_handoffs_and_reports_up(tmp_path):
    def script(role, prompts, after_tools):
        if role == "worker":
            return "worker handoff"
        if after_tools:
            return "waiting"
        if "slice you own" in prompts[0]:
            return [("create_task", {"description": "t"})] if len(prompts) == 1 else "slice report"
        if len(prompts) == 1:
            return [("spawn_subplanner", {"scope": "part"})]
        return "ANSWER"

    llm = Script(script)
    assert RUN("goal", _ctx(tmp_path, llm)) == "ANSWER"
    root = [p for r, p, _ in llm.seen if r == "planner" and p[0].startswith("# Goal")][-1]
    assert any("slice report" in p for p in root) and not any("worker handoff" in p for p in root)


def test_worker_with_unpushed_work_is_reminded_then_reported_as_lost(tmp_path):
    def script(role, prompts, after_tools):
        if role == "worker":
            return "done" if after_tools or len(prompts) > 1 else [("write_file", {"path": "lost.txt", "content": "x"})]
        if after_tools:
            return "waiting"
        return [("create_task", {"description": "t"})] if len(prompts) == 1 else prompts[1]

    llm = Script(script)
    ctx = _ctx(tmp_path, llm)
    assert "never pushed" in RUN("goal", ctx)
    assert ctx.workspace.list() == ["a.txt"]
    assert max(len(p) for r, p, _ in llm.seen if r == "worker") == 3  # the task and two reminders


@pytest.mark.timeout(60) if hasattr(pytest.mark, "timeout") else (lambda f: f)
def test_a_failed_worker_call_ends_the_run_instead_of_hanging(tmp_path):
    def script(role, prompts, after_tools):
        if role == "worker":
            raise RuntimeError("usage limit")
        if after_tools:
            return "waiting"
        if "slice you own" in prompts[0]:
            return [("create_task", {"description": "t"})]
        return [("spawn_subplanner", {"scope": "p"}), ("create_task", {"description": "t"})]

    with pytest.raises(Exception):
        RUN("goal", _ctx(tmp_path, Script(script)))


def test_conflicting_pushes_are_rejected_then_merged_by_the_second_worker(tmp_path):
    ctx = _ctx(tmp_path, None)
    repo = SharedRepo(ctx, "g")
    one, two = repo.clone("one"), repo.clone("two")
    one.ws.write("a.txt", "ONE\n")
    two.ws.write("a.txt", "TWO\n")
    assert one.push("1") == "Pushed to upstream."
    assert "rejected" in two.push("2")
    assert "CONFLICTS in: a.txt" in two.pull()
    assert "conflict markers remain" in two.push("2")
    two.ws.write("a.txt", "ONE TWO\n")
    assert two.push("2") == "Pushed to upstream." and not two.unpushed()
    repo.adopt()
    assert ctx.workspace.read("a.txt") == "ONE TWO\n"
