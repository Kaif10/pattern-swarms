"""OpenAI backend: message translation, reply parsing and the hard spending cap, all offline."""
import json
import threading
from types import SimpleNamespace as NS

import pytest

from swarmbench import BudgetExceeded, Config, registry
from swarmbench.core import Context
from swarmbench.llm import FakeLLM
from swarmbench.openai_llm import OpenAILLM, SpendCap, _strict_ok, to_openai_messages
from swarmbench.runner import run_one


def test_translation_of_a_tool_loop():
    msgs = [
        {"role": "user", "content": "task"},
        {"role": "assistant", "content": [{"type": "text", "text": "looking"},
                                          {"type": "tool_use", "id": "c1", "name": "read_file", "input": {"path": "a"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "body"},
                                     {"type": "text", "text": "Turn limit reached."}]},
        {"role": "system", "content": "note"},
    ]
    out = to_openai_messages("sys", msgs)
    assert [m["role"] for m in out] == ["developer", "user", "assistant", "tool", "user", "developer"]
    assert out[2]["tool_calls"][0]["function"] == {"name": "read_file", "arguments": json.dumps({"path": "a"})}
    assert out[3] == {"role": "tool", "tool_call_id": "c1", "content": "body"}


def test_strict_schema_detection():
    from swarmbench import STR, obj
    assert _strict_ok(obj(a=STR, b={"type": "array", "items": obj(c=STR)}))
    assert not _strict_ok({"type": "object", "properties": {"a": STR}, "required": []})


class _FakeCompletions:
    def __init__(self):
        self.kwargs = []

    def create(self, **kw):
        self.kwargs.append(kw)
        call = NS(id="t1", function=NS(name="list_files", arguments="{}"))
        tools = bool(kw.get("tools")) and len(self.kwargs) == 1
        msg = NS(content=None if tools else "done", tool_calls=[call] if tools else None)
        usage = NS(prompt_tokens=1000, completion_tokens=200,
                   prompt_tokens_details=NS(cached_tokens=400), completion_tokens_details=NS(reasoning_tokens=150))
        return NS(choices=[NS(message=msg, finish_reason="tool_calls" if tools else "stop")], usage=usage,
                  model=kw["model"], service_tier=kw.get("service_tier", "default"))


def _backend(tier="default"):
    llm = OpenAILLM.__new__(OpenAILLM)
    llm.service_tier, llm.max_output_tokens = tier, 8000
    llm.client = NS(chat=NS(completions=_FakeCompletions()))
    return llm


def test_reply_parsing_and_cost():
    llm = _backend()
    r = llm.complete(model="gpt-5-nano", system="s", messages=[{"role": "user", "content": "x"}],
                     tools=[{"name": "list_files", "description": "d", "input_schema": {"type": "object", "properties": {}}}],
                     effort="xhigh")
    assert r.stop_reason == "tool_use" and r.tool_calls[0].name == "list_files"
    assert r.raw_content == [{"type": "tool_use", "id": "t1", "name": "list_files", "input": {}}]
    assert (r.usage.input_tokens, r.usage.cache_read_tokens, r.usage.output_tokens) == (600, 400, 200)
    assert r.extra["cost"] == pytest.approx((600 * 0.05 + 400 * 0.005 + 200 * 0.40) / 1e6)
    assert llm.client.chat.completions.kwargs[0]["reasoning_effort"] == "high"
    flex = _backend("flex").complete(model="gpt-5-nano", system="s", messages=[{"role": "user", "content": "x"}])
    assert flex.extra["cost"] == pytest.approx(r.extra["cost"] / 2)


def test_patterns_run_on_the_openai_backend():
    """Every pattern's conversations survive translation (the fake client checks nothing, but translation runs)."""
    seen = []

    class Recording(_FakeCompletions):
        def create(self, **kw):
            seen.append(to_openai_messages("", []))  # translation already ran inside complete()
            return super().create(**kw)

    import tempfile, pathlib
    for name, fn in registry.patterns().items():
        llm = _backend()
        llm.client = NS(chat=NS(completions=Recording()))
        with tempfile.TemporaryDirectory() as d:
            row = run_one(name, fn, registry.tasks()["logic_grid"](0, 1), llm, Config(model="gpt-5-nano"), pathlib.Path(d))
        assert row["status"] == "ok", (name, row)


class _Pricey(FakeLLM):
    def worst_case_cost(self, model, system, messages, tools):
        return 0.004

    def complete(self, **kw):
        r = super().complete(**kw)
        r.extra["cost"] = 0.003
        return r


def test_spend_cap_is_never_exceeded_even_in_parallel():
    cap = SpendCap(_Pricey(), max_cost=0.02)
    errors = []

    def call():
        try:
            cap.complete(model="m", system="", messages=[{"role": "user", "content": "x"}])
        except BudgetExceeded:
            errors.append(1)

    threads = [threading.Thread(target=call) for _ in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert cap.spent <= 0.02 and errors and cap.calls + len(errors) == 20


def test_session_cap_marks_the_run(tmp_path):
    cap = SpendCap(_Pricey(), max_cost=0.0)
    row = run_one("single_agent", registry.patterns()["single_agent"], registry.tasks()["logic_grid"](0, 1), cap, Config(), tmp_path)
    assert row["status"] == "session_cap_reached" and row["llm_calls"] == 0
