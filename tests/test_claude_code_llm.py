"""Offline tests for ClaudeCodeLLM: transcript rendering, tool-call parsing and failure handling (no claude calls)."""
import pytest

from swarmbench.claude_code_llm import ClaudeCodeError, ClaudeCodeLLM, _render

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


def test_usage_limit_raises(monkeypatch):
    llm = ClaudeCodeLLM()

    class P:
        stdout = '{"result": "You\'ve hit your limit", "is_error": false}'
    monkeypatch.setattr("subprocess.run", lambda *a, **k: P())
    with pytest.raises(ClaudeCodeError):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
