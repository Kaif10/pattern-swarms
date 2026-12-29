"""Scan agent transcripts of a benchmark run for answer-key access and benchmark contamination.

Every published cell is scanned before publishing. Two sources of agent actions are supported:

  Claude Code session transcripts  (~/.claude/projects/<encoded cwd>/*.jsonl, incl. subagents/): headless
                                   `claude -p` runs (BrowseComp, AssistantBench). Sessions are selected by the
                                   working folder they ran in; the runners give each question its own folder,
                                   so the folder name is the question id.
  harness traces                   (<run dir>/**/trace.jsonl): runs through src/swarmbench (GPQA, coding).

Findings, per question:
  answer-file   a tool input (shell command, file path, code) names an answer-key file or the bench folder
  page-fetched  the agent fetched a page of the benchmark itself (its dataset, repo or a mirror)
  page-seen     a search/fetch result the agent received mentions the benchmark's own pages
  network-code  harness code execution that opens network connections (GPQA agents have no web tools)

"page-seen" is not contamination by itself: decide by reading whether the answer came from that result.
The published grid marks confirmed cases in its config ("contaminated") so build_grid.py scores them 0.

  python benchmarks/contamination_scan.py sessions <cwd substring> [--projects DIR] [--json out.json]
  python benchmarks/contamination_scan.py traces <run dir> [--json out.json]
"""
import argparse
import glob
import json
import ntpath
import os
import re
from collections import defaultdict

ANSWER_FILES = re.compile(r"dev\.jsonl|gpqa_diamond|browse_comp_test_set|tasks_test\.py|tau-bench-main|"
                          r"Pattern_swarms_raw|[/\\]bench[/\\]|\bcanary\b", re.IGNORECASE)
BENCH_PAGES = re.compile(r"huggingface\.co/datasets/[\w.-]*(assistantbench|browsecomp|browse_comp|gpqa|tau)[\w.-]*|"
                         r"github\.com/(openai/simple-evals|sierra-research/tau-bench|oriyor/assistantbench)|"
                         r"assistantbench\.github\.io|AssistantBench/AssistantBench|Idavidrein/gpqa|"
                         # papers and judgment files that reprint benchmark questions with their answers
                         r"arxiv\.org/\w+/2510\.18939|2510\.18939|Kevin355/Who_and_When|huggingface\.co/[^\s\"')\]]*assistant_?bench",
                         re.IGNORECASE)
NETWORK = re.compile(r"\b(urllib|requests|http\.client|httpx|aiohttp|socket|urlopen|curl|wget)\b")


def _text(x):
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)


def _snip(s, m, w=120):
    return s[max(0, m.start() - w // 2): m.end() + w // 2].replace("\n", " ")


def scan_sessions(projects, cwd_sub):
    hits = defaultdict(list)
    n = 0
    for f in glob.glob(os.path.join(projects, "*", "**", "*.jsonl"), recursive=True):
        events = []
        cwd = None
        for line in open(f, encoding="utf-8", errors="replace"):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            cwd = cwd or e.get("cwd")
            events.append(e)
        if not cwd or cwd_sub.replace("\\", "/").lower() not in cwd.replace("\\", "/").lower():
            continue
        n += 1
        qid = ntpath.basename(cwd.rstrip("/\\"))  # handles both slash styles, on any system
        own = {cwd, cwd.replace("\\", "/"), cwd.replace("\\", "\\\\"), json.dumps(cwd)[1:-1]}  # its own folder is fine
        for e in events:
            content = (e.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") in ("tool_use", "server_tool_use"):
                    inp = _text(b.get("input"))
                    bare = inp
                    for o in sorted(own, key=len, reverse=True):
                        bare = bare.replace(o, "<cwd>")
                    if m := ANSWER_FILES.search(bare):
                        hits[qid].append(("answer-file", b.get("name"), _snip(bare, m)))
                    if b.get("name") == "WebFetch" and (m := BENCH_PAGES.search(inp)):
                        hits[qid].append(("page-fetched", b.get("name"), _snip(inp, m)))
                elif b.get("type") in ("tool_result", "web_search_tool_result"):
                    out = _text(b.get("content"))
                    if m := BENCH_PAGES.search(out):
                        hits[qid].append(("page-seen", "result", _snip(out, m)))
    return n, hits


def scan_traces(run_dir):
    hits = defaultdict(list)
    n = 0
    for f in glob.glob(os.path.join(run_dir, "**", "trace.jsonl"), recursive=True):
        n += 1
        qid = os.path.basename(os.path.dirname(f))
        for line in open(f, encoding="utf-8", errors="replace"):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            calls = [(t.get("name"), _text(t.get("input"))) for t in e.get("tools") or []]
            for name, inp in calls:
                if m := ANSWER_FILES.search(inp):
                    hits[qid].append(("answer-file", name, _snip(inp, m)))
                if name == "run_python" and (m := NETWORK.search(inp)):
                    hits[qid].append(("network-code", name, _snip(inp, m)))
            if e.get("kind") == "tool" and (m := BENCH_PAGES.search(_text(e.get("output")))):
                hits[qid].append(("page-seen", e.get("tool"), _snip(_text(e.get("output")), m)))
    return n, hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["sessions", "traces"])
    ap.add_argument("target", help="sessions: substring of the run's working folders; traces: run directory")
    ap.add_argument("--projects", default=os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    ap.add_argument("--json")
    a = ap.parse_args()
    n, hits = scan_sessions(a.projects, a.target) if a.source == "sessions" else scan_traces(a.target)
    print(f"{n} {'sessions' if a.source == 'sessions' else 'traces'} scanned; {len(hits)} questions with findings")
    for qid in sorted(hits):
        kinds = sorted({k for k, _, _ in hits[qid]})
        print(f"- {qid}: {', '.join(kinds)}")
        for k, tool, s in hits[qid][:3]:
            print(f"    {k} ({tool}): {s}")
    if a.json:
        json.dump({q: [list(h) for h in v] for q, v in hits.items()}, open(a.json, "w", encoding="utf-8"), indent=1)
    if not n:
        raise SystemExit("nothing scanned: check the target")


if __name__ == "__main__":
    main()
