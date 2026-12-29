"""LLM backend that answers each harness model call with one headless Claude Code session (`claude -p`).

Lets the patterns in patterns/ run unchanged on a Claude Code subscription, with every agent on the same
model. Each call is stateless: the harness resends the agent's whole conversation, which is rendered as a
transcript. Claude Code's own system prompt and built-in tools are replaced: the agent's system prompt is
passed with --system-prompt-file, and the harness's tools (list_files, read_file, write_file, run_python and
any coordination tools) are offered as real tools by tool_server.py. The session is limited to one model turn:
the tool calls in it are executed by the harness, and their results are sent back in the next call. A requested
output schema is enforced by Claude Code. Any failed call (crash, usage limit, unparseable output) raises
ClaudeCodeError, so a run is never scored on a broken call.

Until 2026-12-29 the tools were only described in the system prompt and returned as JSON. Models mostly tried to call
them directly first and were told "No such tool available", and some agents concluded that they had no tools.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid

from .llm import LLMResponse, ModelCallFailed, ToolCall, Usage

TOOL_NOTE = """

# Conversation
The conversation so far is given to you as a record, including your earlier tool calls and their outputs. Carry on
from where it ends: call the tools you need next, or give your final reply when you are done. You see the outputs of
your tool calls in the next message. Your tools work in your task's working directory: give paths relative to it, and
ignore any other folder named in your environment details."""
CARRY_ON = """

(End of the record. Continue now. A tool runs only if you really call it: never write a tool call or a tool output as text.)"""
# A reply that writes these out has imitated the record instead of calling a tool; its "outputs" are invented.
IMITATED = re.compile(r"</?past_tool_(call|output)\b|\[assistant tool call|\[tool result|<function_calls>|<invoke name=|</?tool_(call|result|use)>")
TOOL_SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tool_server.py")
PREFIX = "mcp__harness__"  # how Claude Code names the tools of an MCP server called "harness"


class ClaudeCodeError(ModelCallFailed):
    pass


def _parse_stream(out: str) -> dict:
    """The final result event of a stream-json session, plus the tool calls and text of the model's first reply."""
    result, first, calls, text, offered, later = None, None, [], [], None, 0
    for line in out.split("\n"):  # not splitlines(): JSON strings may hold U+2028 and similar
        if not line.strip():
            continue
        e = json.loads(line)
        if e.get("type") == "result":
            result = e
        elif e.get("type") == "system" and e.get("subtype") == "init":
            offered = e.get("tools") or []
        elif e.get("type") == "assistant" and not e.get("error"):
            first = first or e["message"].get("id")
            if e["message"].get("id") == first:
                for b in e["message"].get("content") or []:
                    if b.get("type") == "tool_use" and b["name"] != "StructuredOutput":
                        calls.append({"name": b["name"].removeprefix(PREFIX), "input": b.get("input") or {}})
                    elif b.get("type") == "text":
                        text.append(b["text"])
            else:  # only while correcting a reply that missed the schema; such calls are never carried out
                later += sum(b.get("type") == "tool_use" and b["name"] != "StructuredOutput" for b in e["message"].get("content") or [])
    if result is None:
        raise ValueError("no result event")
    return {**result, "calls": calls, "text": "\n".join(text), "offered": offered, "later_calls": later}


def _render(messages: list) -> str:
    out = []
    for m in messages:
        content = m["content"]
        if isinstance(content, str):
            out.append(f"[{m['role']}]\n{content}")
            continue
        for b in content:
            t = b.get("type")
            if t == "text":
                out.append(f"[{m['role']}]\n{b['text']}")
            elif t == "tool_use":
                out.append(f'<past_tool_call id="{b["id"]}" tool="{b["name"]}">\n{json.dumps(b["input"], ensure_ascii=False)}\n</past_tool_call>')
            elif t == "tool_result":
                err = ' error="true"' if b.get("is_error") else ""
                out.append(f'<past_tool_output id="{b["tool_use_id"]}"{err}>\n{b["content"]}\n</past_tool_output>')
    return "\n\n".join(out)


class _Transient(ClaudeCodeError):
    pass


class _TimedOut(ClaudeCodeError):
    pass


_TRANSIENT = ("connection", "econnreset", "etimedout", "socket hang up", "overloaded", "529", "500", "502",
              "503", "504", "network", "fetch failed")


def _is_transient(result: str) -> bool:
    r = result[:300].lower()
    if not r.strip():  # an error with no message: the connection died (e.g. across a laptop sleep)
        return True
    return "api error" in r and any(k in r for k in _TRANSIENT)


class ClaudeCodeLLM:
    def __init__(self, timeout: int = 900):
        self.timeout = timeout

    def _run(self, cmd: list[str], prompt: str, cwd: str, env: dict) -> str:
        """Run one call with a hard wall-clock limit. On timeout the whole process tree is
        killed: a plain subprocess timeout can leave a hung call (and its pipes) alive."""
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", cwd=cwd, env=env)
        try:
            out, _ = p.communicate(prompt, timeout=self.timeout)
            return out
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            p.kill()
            try:
                p.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                pass
            raise _TimedOut(f"claude -p timed out after {self.timeout}s")

    def _call(self, model: str, system: str, prompt: str, schema: dict | None, tools=None) -> dict:
        cmd = ["claude", "-p", "--model", model, "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
               "--setting-sources", "", "--tools", ""]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema)]
        with tempfile.TemporaryDirectory() as cwd:
            sp = os.path.join(cwd, "system.md")
            with open(sp, "w", encoding="utf-8") as f:
                f.write(system or "You are a helpful assistant.")
            cmd += ["--system-prompt-file", sp]
            if tools:
                specs, conf = os.path.join(cwd, "tools.json"), os.path.join(cwd, "mcp.json")
                with open(specs, "w", encoding="utf-8") as f:
                    json.dump(tools, f)
                server = {"command": sys.executable, "args": ["-I", "-S", TOOL_SERVER, specs]}
                with open(conf, "w", encoding="utf-8") as f:
                    json.dump({"mcpServers": {"harness": server}}, f)
                cmd += ["--mcp-config", conf, "--allowedTools", "mcp__harness"]
            env = dict(os.environ, ENABLE_TOOL_SEARCH="false", MCP_CONNECTION_NONBLOCKING="false",
                       ANTHROPIC_DEFAULT_HAIKU_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model,
                       CLAUDE_CODE_SUBAGENT_MODEL=model)
            # Hung calls and transient API/network errors (connection drops, overload, 5xx) produce no
            # answer, so they are retried. Usage limits and other errors still stop the run.
            no_output, spent = 0, 0.0
            for attempt in range(12):
                try:
                    try:
                        # a reply that missed the schema gets two more turns to correct it
                        d = _parse_stream(self._run(cmd + ["--max-turns", "3" if no_output and schema is not None else "1"], prompt, cwd, env))
                    except ClaudeCodeError:
                        raise
                    except Exception as e:  # noqa: BLE001
                        raise ClaudeCodeError(f"claude -p failed: {e!r}"[:300]) from e
                    result = d.get("result") or ""
                    if "hit your" in result[:200].lower():
                        raise ClaudeCodeError(f"claude -p error: {result[:200]}")
                    if d.get("is_error") and d.get("subtype") != "error_max_turns":
                        raise _Transient(f"claude -p error: {result[:200]}") if _is_transient(result) \
                            else ClaudeCodeError(f"claude -p error: {result[:200]}")
                    if tools and {PREFIX + t["name"] for t in tools} - set(d["offered"] or []):
                        spent += d.get("total_cost_usd") or 0
                        raise _Transient("the model was not offered all of its tools")
                    # Replies that can't be used are asked for again: cut off, imitating the record, or (without tool
                    # calls) missing the schema or the reply itself.
                    calls = tools and d["calls"]
                    said = "\n".join([d["text"], result, json.dumps(d.get("structured_output"), ensure_ascii=False)])
                    if (d.get("stop_reason") == "max_tokens" or tools and IMITATED.search(said) or not calls and d["later_calls"] or not calls and
                            d.get("structured_output") is None and (schema is not None or d.get("subtype") == "error_max_turns")):
                        no_output += 1
                        spent += d.get("total_cost_usd") or 0  # paid for, so counted
                        if no_output >= 5:
                            raise ClaudeCodeError("claude -p returned no usable output (5 tries)")
                        continue
                    return {**d, "total_cost_usd": (d.get("total_cost_usd") or 0) + spent, "rejected": no_output}
                except (_Transient, _TimedOut) as e:
                    if attempt >= 7:
                        raise ClaudeCodeError(str(e)) from e
                    time.sleep(min(60 * (attempt + 1), 300))  # about 25 minutes in all before giving up
        raise AssertionError("unreachable")

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        prompt = _render(messages)
        if tools:
            d = self._call(model, (system or "") + TOOL_NOTE, prompt + CARRY_ON, schema, tools)
            calls = [ToolCall(f"call_{uuid.uuid4().hex[:8]}", c["name"], dict(c["input"])) for c in d["calls"]]
            text = d["text"] if calls else json.dumps(d["structured_output"]) if schema else (d.get("result") or "")
        else:
            d = self._call(model, system, prompt, schema)
            calls = []
            text = json.dumps(d["structured_output"]) if schema else (d.get("result") or "")
        raw = ([{"type": "text", "text": text}] if text else []) + \
              [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
        mu = d.get("modelUsage") or {}
        served = ",".join(mu) or model
        u = Usage(sum(v.get("inputTokens", 0) for v in mu.values()), sum(v.get("outputTokens", 0) for v in mu.values()),
                  sum(v.get("cacheReadInputTokens", 0) for v in mu.values()),
                  sum(v.get("cacheCreationInputTokens", 0) for v in mu.values()))
        return LLMResponse(raw_content=raw, text=text, tool_calls=calls,
                           stop_reason="tool_use" if calls else "end_turn", usage=u, model=served,
                           extra={"cost": d.get("total_cost_usd") or 0.0, "rejected": d.get("rejected", 0)})
