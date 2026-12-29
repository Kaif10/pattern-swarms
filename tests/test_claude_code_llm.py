"""Offline tests for ClaudeCodeLLM: transcript rendering, tool-call parsing and failure handling (no claude calls)."""
import json
import subprocess
import sys

import pytest

from swarmbench.claude_code_llm import PREFIX, TOOL_SERVER, ClaudeCodeError, ClaudeCodeLLM, _is_transient, _render, _TimedOut

TOOLS = [{"name": "run_python", "description": "Run Python.", "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}}}]


def test_render_covers_text_tool_use_and_results():
    msgs = [{"role": "user", "content": "task"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "run_python", "input": {"code": "1"}}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "out", "is_error": True}]}]
    r = _render(msgs)
    assert "[user]\ntask" in r and "run_python" in r and '<past_tool_output id="c1" error="true">\nout' in r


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


OK = '{"type": "result", "result": "fine", "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'
DROP = '{"type": "result", "result": "API Error: Connection dropped (ECONNRESET).", "is_error": true}'


def test_usage_limit_stops_without_retry(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"type": "result", "result": "You\'ve hit your limit", "is_error": false}'])
    with pytest.raises(ClaudeCodeError, match="hit your"):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 1


def test_auth_error_stops_without_retry(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"type": "result", "result": "Failed to authenticate: this login reached its time limit", "is_error": true}'])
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
NO_OUTPUT = '{"type": "result", "result": "", "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'
WITH_OUTPUT = '{"type": "result", "result": "", "structured_output": {"a": "x"}, "is_error": false, "modelUsage": {}, "total_cost_usd": 0}'


def test_missing_structured_output_retried(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [NO_OUTPUT, NO_OUTPUT, WITH_OUTPUT])
    llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], schema=SCHEMA)
    assert len(calls) == 3


def test_missing_structured_output_gives_up_after_five(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, [NO_OUTPUT])
    with pytest.raises(ClaudeCodeError, match="no usable output"):
        llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], schema=SCHEMA)
    assert len(calls) == 5


def test_empty_error_is_retried(monkeypatch):
    llm = ClaudeCodeLLM()
    calls = _scripted(monkeypatch, llm, ['{"type": "result", "result": "", "is_error": true}', OK])
    llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}])
    assert len(calls) == 2


def _reply(mid, *blocks):
    return json.dumps({"type": "assistant", "message": {"id": mid, "content": list(blocks)}})


def _use(name, **inp):
    return {"type": "tool_use", "name": name, "input": inp}


def _end(**kw):
    return json.dumps({"type": "result", "subtype": "error_max_turns", "is_error": True, "total_cost_usd": 0.5,
                       "modelUsage": {"m": {"inputTokens": 5, "outputTokens": 7}}, **kw})


def _init(*names):
    return json.dumps({"type": "system", "subtype": "init", "tools": [PREFIX + n for n in names]})


def test_tool_calls_come_from_the_first_reply_with_their_types(monkeypatch):
    llm = ClaudeCodeLLM()
    cmds = _scripted(monkeypatch, llm, ["\n".join([
        _init("run_python"), _reply("m1", {"type": "text", "text": "Checking."}), _reply("m1", _use(PREFIX + "run_python", code="1", n=[4])),
        _reply("m1", _use(PREFIX + "run_python", code="2")), _reply("m2", _use(PREFIX + "run_python", code="3")), _end()])])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS)
    assert [(c.name, c.input) for c in r.tool_calls] == [("run_python", {"code": "1", "n": [4]}), ("run_python", {"code": "2"})]
    assert r.text == "Checking." and r.stop_reason == "tool_use" and r.extra["cost"] == 0.5 and r.usage.output_tokens == 7
    assert "--mcp-config" in cmds[0] and cmds[0][-2:] == ["--max-turns", "1"]


def test_final_answer_with_schema(monkeypatch):
    llm = ClaudeCodeLLM()
    _scripted(monkeypatch, llm, ["\n".join([_init("run_python"), _reply("m1", _use("StructuredOutput", better_idea="2")),
                                            _end(subtype="success", is_error=False, structured_output={"better_idea": "2"})])])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS,
                     schema={"type": "object", "properties": {"better_idea": {"type": "string"}}})
    assert r.stop_reason == "end_turn" and r.text == '{"better_idea": "2"}'


def test_a_call_without_its_tools_is_retried_never_used(monkeypatch):
    llm = ClaudeCodeLLM()
    blind = "\n".join([_init(), _reply("m1", {"type": "text", "text": "I have no tools"}), _end(subtype="success", is_error=False, result="I have no tools")])
    good = "\n".join([_init("run_python"), _reply("m1", _use(PREFIX + "run_python", code="1")), _end()])
    cmds = _scripted(monkeypatch, llm, [blind, good])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS)
    assert len(cmds) == 2 and r.tool_calls[0].input == {"code": "1"}


def test_the_tool_server_advertises_the_harness_tools(tmp_path):
    (tmp_path / "t.json").write_text(json.dumps(TOOLS), encoding="utf-8")
    ask = [{"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"method": "notifications/initialized"},
           {"id": 2, "method": "tools/list"}]
    p = subprocess.run([sys.executable, "-I", "-S", TOOL_SERVER, str(tmp_path / "t.json")], input="\n".join(map(json.dumps, ask)) + "\n",
                       capture_output=True, text=True, timeout=30)
    out = [json.loads(x) for x in p.stdout.splitlines()]
    assert [x["id"] for x in out] == [1, 2] and out[1]["result"]["tools"][0]["inputSchema"] == TOOLS[0]["input_schema"]


def test_unicode_line_separators_in_a_reply_are_kept(monkeypatch):
    llm = ClaudeCodeLLM()
    _scripted(monkeypatch, llm, [json.dumps({"type": "result", "result": "a\u2028b\u0085c", "is_error": False}, ensure_ascii=False)])
    assert llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}]).text == "a\u2028b\u0085c"


def test_cost_of_a_reply_that_missed_the_schema_is_counted(monkeypatch):
    llm = ClaudeCodeLLM()
    empty = _end(subtype="success", is_error=False, result="x", total_cost_usd=0.25)
    good = _end(subtype="success", is_error=False, result="", structured_output={"a": 1})
    cmds = _scripted(monkeypatch, llm, [empty, good])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], schema={"type": "object"})
    assert r.text == '{"a": 1}' and r.extra["cost"] == 0.75 and cmds[1][-1] == "3"


@pytest.mark.parametrize("text", ['<past_tool_call id="1" tool="run_python">', "[assistant tool call c9] run_python {}\n[tool result c9]\nexit code 0"])
def test_a_tool_call_written_as_text_is_never_accepted(monkeypatch, text):
    llm = ClaudeCodeLLM()
    fake = "\n".join([_init("run_python"), _reply("m1", {"type": "text", "text": text}), _end(subtype="success", is_error=False, result=text)])
    good = "\n".join([_init("run_python"), _reply("m1", _use(PREFIX + "run_python", code="1")), _end()])
    cmds = _scripted(monkeypatch, llm, [fake, good])
    r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS)
    assert len(cmds) == 2 and r.tool_calls[0].input == {"code": "1"} and r.extra["cost"] == 1.0


def test_unusable_replies_are_asked_for_again(monkeypatch):
    good = "\n".join([_init("run_python"), _reply("m1", _use(PREFIX + "run_python", code="1")), _end()])
    call = _reply("m1", _use(PREFIX + "run_python", code="bad"))
    for bad in ("\n".join([call, _end()]),  # no list of offered tools
                "\n".join([_init("run_python"), call, _end(stop_reason="max_tokens")]),
                "\n".join([_init("run_python"), call, _end(subtype="error_during_execution", result="API Error: Connection dropped")]),
                "\n".join([_init("run_python"), _reply("m1", {"type": "text", "text": "a"}), _reply("m2", _use(PREFIX + "run_python", code="bad")),
                           _end(subtype="success", is_error=False, structured_output={"a": 1})])):
        llm = ClaudeCodeLLM()
        cmds = _scripted(monkeypatch, llm, [bad, good])
        r = llm.complete(model="m", system="s", messages=[{"role": "user", "content": "x"}], tools=TOOLS, schema={"type": "object"})
        assert len(cmds) == 2 and r.tool_calls[0].input == {"code": "1"}
