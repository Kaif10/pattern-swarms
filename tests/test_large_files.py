"""Large-repository mode of the workspace tools (SWE-bench): line ranges and exact-text edits, same tool names."""
from swarmbench.core import Config, Context
from swarmbench.llm import FakeLLM
from swarmbench.workspace import Workspace


def _tools(tmp_path, big):
    ws = Workspace(tmp_path)
    ws.write("m.py", "\n".join(f"line {i}" for i in range(1, 101)) + "\n")
    ctx = Context(FakeLLM(), Config(large_files=big), ws)
    return ws, {t.name: t for t in ctx.tools()}


def test_default_tools_unchanged(tmp_path):
    _, t = _tools(tmp_path, False)
    assert list(t) == ["list_files", "read_file", "write_file", "run_python"]
    assert t["read_file"].input_schema["required"] == ["path"] and "old" not in t["write_file"].input_schema["properties"]


def test_read_range_and_edit(tmp_path):
    ws, t = _tools(tmp_path, True)
    assert list(t) == ["list_files", "read_file", "write_file", "run_python"]
    out = t["read_file"].fn({"path": "m.py", "start_line": 10, "end_line": 12})
    assert out.splitlines() == ["[m.py: lines 10-12 of 100]", "10: line 10", "11: line 11", "12: line 12"]
    assert t["write_file"].fn({"path": "m.py", "old": "line 50\n", "content": "LINE 50\n"}) == "edited m.py"
    text = ws.read("m.py")
    assert "LINE 50" in text and text.count("\n") == 100  # rest of the file kept
    assert "not changed" in t["write_file"].fn({"path": "m.py", "old": "line 1", "content": "x"})  # matches line 1, 10-19, 100
    assert t["write_file"].fn({"path": "n.py", "content": "new\n"}) == "wrote n.py"
