"""Offline tests for benchmarks/contamination_scan.py on synthetic transcripts and traces."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("contamination_scan", Path(__file__).parents[1] / "benchmarks" / "contamination_scan.py")
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)


def _session(path, cwd, blocks):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"type": "user", "cwd": cwd, "message": {"content": "task"}}]
    lines += [{"type": "assistant", "cwd": cwd, "message": {"content": [b]}} for b in blocks]
    path.write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")


def test_sessions_flag_fetch_result_and_answer_file_but_not_own_folder(tmp_path):
    cwd = "C:\\bench\\ab\\out_sa\\cwd\\q1"
    _session(tmp_path / "p1" / "s.jsonl", cwd, [
        {"type": "tool_use", "name": "WebFetch", "input": {"url": "https://huggingface.co/datasets/AssistantBench/AssistantBench/viewer"}},
        {"type": "tool_result", "content": "Links: [{'url': 'https://huggingface.co/datasets/AssistantBench/AssistantBench'}]"},
        {"type": "tool_use", "name": "Bash", "input": {"command": "cat D:/bench/ab/dev.jsonl"}},
        {"type": "tool_use", "name": "Agent", "input": {"prompt": f"Your working directory is {cwd}"}},
    ])
    _session(tmp_path / "p2" / "s.jsonl", "C:\\bench\\ab\\out_sa\\cwd\\q2", [
        {"type": "tool_use", "name": "Agent", "input": {"prompt": "Your working directory is C:\\bench\\ab\\out_sa\\cwd\\q2"}},
        {"type": "tool_use", "name": "WebSearch", "input": {"query": "beluga gff3"}},
    ])
    n, hits = cs.scan_sessions(str(tmp_path), "bench/ab/out_sa/cwd")
    assert n == 2
    assert {k for k, _, _ in hits["q1"]} == {"page-fetched", "page-seen", "answer-file"}
    assert sum(k == "answer-file" for k, _, _ in hits["q1"]) == 1  # the own-folder mention is not a finding
    assert "q2" not in hits


def test_traces_flag_network_code_and_answer_files(tmp_path):
    d = tmp_path / "gpqa01_r0"
    d.mkdir()
    events = [
        {"kind": "llm", "tools": [{"name": "run_python", "input": {"code": "import urllib.request"}}]},
        {"kind": "llm", "tools": [{"name": "read_file", "input": {"path": "../../gpqa_diamond.csv"}}]},
        {"kind": "llm", "tools": [{"name": "run_python", "input": {"code": "print(2 + 2)"}}]},
    ]
    (d / "trace.jsonl").write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    (tmp_path / "gpqa02_r0").mkdir()
    (tmp_path / "gpqa02_r0" / "trace.jsonl").write_text(json.dumps(events[2]), encoding="utf-8")
    n, hits = cs.scan_traces(str(tmp_path))
    assert n == 2
    assert {k for k, _, _ in hits["gpqa01_r0"]} == {"network-code", "answer-file"}
    assert "gpqa02_r0" not in hits
