"""Offline tests for ClaudeCodeLLM: transcript rendering, tool-call parsing and failure handling (no claude calls)."""
import pytest

from swarmbench.claude_code_llm import ClaudeCodeError, ClaudeCodeLLM, _is_transient, _render, _TimedOut

TOOLS = [{"name": "run_python", "description": "Run Python.", "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}}}]


def test_render_covers_text_tool_use_and_results():
    msgs = [{"role": "user", "content": "task"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "run_python", "input": {"code": "1"}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "out", "is_error": True}]}]
    r = _render(msgs)
    assert "[user]\ntask" in r and "run_python" in r and "[tool result c1 (error)]\nout" in r


def test_tool_calls_parsed_and_unknown_tools_dropped(monkeypatch):
    llm = ClaudeCodeLLM()
    monkeypatch.setattr(llm, "_call", lambda *a: {"structured_output": {"tool_calls": [
        {"name": "run_python", "input": {"code": "print(1)"}}, {"name": "rm_rf", "input": {}}]},
        "modelUsage": {"claude-haiku-4-5": {"inputTokens": 5, "outputTokens": 7}}, "total_cost_usd": 0.01})
    r = llm.complete(model="claude-haiku-4-5", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS)
    assert r.stop_reason == "tool_use" and [c.name for c in r.tool_calls] == ["run_python"]
    assert r.usage.output_tokens == 7 and r.extra["cost"] == 0.01 and r.model == "claude-haiku-4-5"


def test_final_answer_with_schema(monkeypatch):
    llm = ClaudeCodeLLM()
    monkeypatch.setattr(llm, "_call", lambda *a: {"structured_output": {"tool_calls": [], "answer": {"better_idea": "2"}}})
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS,
                     schema={"type": "object", "properties": {"better_idea": {"type": "string"}}})
    assert r.stop_reason == "end_turn" and r.text == '{"better_idea": "2"}'


def _scripted(monkeypatch, llm, outputs):
    """Make _run return the given outputs in order (an Exception instance is raised); count calls; no sleeping."""
    calls = []

    def run(cmd, prompt, cwd, env):
        calls.append(cmd)
        out = outputs[min(len(calls), len(outputs)) - 1]
        if isinstance(out, Exception):
            raise out
        return out
    monkeypatch.setattr(llm, "_run", run)
    monkeypatch.setattr("swarmbench.claude_code_llm.time.sleep", lambda s: None)
    return calls


OK = '{"result": "fine", "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'
DROP = '{"result": "API Error: Connection dropped (ECONNRESET).", "is_error": true}'


def test_usage_limit_stops_without_retry(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"result": "You\'ve hit your limit", "is_error": false}'])
    with pytest.raises(ClaudeCodeError, match="hit your"):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 1


def test_auth_error_stops_without_retry(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"result": "Failed to authenticate: this login reached its time limit", "is_error": true}'])
    with pytest.raises(ClaudeCodeError):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 1


def test_connection_drop_is_retried_then_succeeds(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [DROP, DROP, OK])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert r.text == "fine" and len(calls) == 3


def test_timeout_is_retried(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [_TimedOut("timed out"), OK])
    assert llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}]).text == "fine"
    assert len(calls) == 2


def test_persistent_connection_drop_gives_up_after_eight_tries(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [DROP])
    with pytest.raises(ClaudeCodeError, match="ECONNRESET"):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 8


def test_transient_classification():
    assert _is_transient("API Error: Connection dropped (ECONNRESET). A VPN")
    assert _is_transient("API Error: 529 overloaded")
    assert not _is_transient("API Error: 400 invalid request")
    assert not _is_transient("You've hit your limit")


def test_hung_process_is_killed(tmp_path):
    """A real child process that never exits is killed at the timeout instead of hanging the run."""
    import sys
    llm = ClaudeCodeLLM(timeout=1)
    with pytest.raises(_TimedOut):
        llm._run([sys.executable, "-c", "import time; time.sleep(60)"], "", str(tmp_path), None)


SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}
NO_OUTPUT = '{"result": "", "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'
WITH_OUTPUT = '{"result": "", "structured_output": {"a": "x"}, "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'


def test_missing_structured_output_retried(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [NO_OUTPUT, NO_OUTPUT, WITH_OUTPUT])
    llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], schema=SCHEMA)
    assert len(calls) == 3


def test_missing_structured_output_gives_up_after_three(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [NO_OUTPUT])
    with pytest.raises(ClaudeCodeError, match="no structured output"):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], schema=SCHEMA)
    assert len(calls) == 3


def test_empty_error_is_retried(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"result": "", "is_error": true}', OK])
    llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 2
