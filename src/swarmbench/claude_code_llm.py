"""LLM backend that answers each harness model call with one headless Claude Code session (`claude -p`).

Lets the patterns in patterns/ run unchanged on a Claude Code subscription, with every agent on the same
model. Each call is stateless: the harness resends the agent's whole conversation, which is rendered as a
transcript. Claude Code's own system prompt and built-in tools are replaced: the agent's system prompt is
passed with --system-prompt-file, and the harness's tools (list_files, read_file, write_file, run_python and
any coordination tools) are offered through a JSON schema. The model answers with the tool calls it wants
(executed by the harness, results sent back in the next call) or with its final reply. A requested output
schema is enforced the same way. Any failed call (crash, usage limit, unparseable output) raises
ClaudeCodeError, so a run is never scored on a broken call.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import tempfile
import uuid

from .llm import LLMResponse, ToolCall, Usage

TOOL_NOTE = """

# Tools
You can call these tools. Their results are returned to you in the next message.
{specs}

# How to respond
Reply with a JSON object. To call tools, list them in "tool_calls" (each with "name" and "input"); several calls
in one reply run in parallel. When you are done and want to give your final reply instead, set "tool_calls" to an
empty list and put the reply in "answer"."""


class ClaudeCodeError(RuntimeError):
    pass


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
                out.append(f"[assistant tool call {b['id']}] {b['name']} {json.dumps(b['input'], ensure_ascii=False)}")
            elif t == "tool_result":
                err = " (error)" if b.get("is_error") else ""
                out.append(f"[tool result {b['tool_use_id']}{err}]\n{b['content']}")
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

    def _call(self, model: str, system: str, prompt: str, schema: dict | None) -> dict:
        cmd = ["claude", "-p", "--model", model, "--output-format", "json", "--strict-mcp-config",
               "--setting-sources", "", "--tools", ""]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema)]
        with tempfile.TemporaryDirectory() as cwd:
            sp = os.path.join(cwd, "system.md")
            with open(sp, "w", encoding="utf-8") as f:
                f.write(system or "You are a helpful assistant.")
            cmd += ["--system-prompt-file", sp]
            env = dict(os.environ, ANTHROPIC_DEFAULT_HAIKU_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model,
                       CLAUDE_CODE_SUBAGENT_MODEL=model)
            # Hung calls and transient API/network errors (connection drops, overload, 5xx) produce no
            # answer, so they are retried. Usage limits and other errors still stop the run.
            no_output = 0
            for attempt in range(8):
                try:
                    try:
                        d = json.loads(self._run(cmd, prompt, cwd, env))
                    except ClaudeCodeError:
                        raise
                    except Exception as e:  # noqa: BLE001
                        raise ClaudeCodeError(f"claude -p failed: {e!r}"[:300]) from e
                    result = d.get("result") or ""
                    if "hit your" in result[:200].lower():
                        raise ClaudeCodeError(f"claude -p error: {result[:200]}")
                    if d.get("is_error"):
                        raise _Transient(f"claude -p error: {result[:200]}") if _is_transient(result) \
                            else ClaudeCodeError(f"claude -p error: {result[:200]}")
                    if schema is not None and d.get("structured_output") is None:
                        # an occasional sampling failure: the same call is retried twice, then the run stops
                        no_output += 1
                        if no_output >= 3:
                            raise ClaudeCodeError("claude -p returned no structured output (3 tries)")
                        continue
                    return d
                except (_Transient, _TimedOut) as e:
                    if attempt == 7:
                        raise ClaudeCodeError(str(e)) from e
                    time.sleep(min(60 * (attempt + 1), 300))  # about 25 minutes in all before giving up
        raise AssertionError("unreachable")

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        prompt = _render(messages)
        if tools:
            names = [t["name"] for t in tools]
            call_schema = {"anyOf": [{"type": "object", "properties": {"name": {"const": t["name"]},
                                                                         "input": t["input_schema"]},
                                      "required": ["name", "input"]} for t in tools]}
            wrapper = {"type": "object",
                       "properties": {"tool_calls": {"type": "array", "items": call_schema},
                                      "answer": schema if schema else {"type": "string"}},
                       "required": ["tool_calls"]}
            specs = "\n".join(json.dumps(t, ensure_ascii=False) for t in tools)
            d = self._call(model, (system or "") + TOOL_NOTE.format(specs=specs), prompt, wrapper)
            out = d["structured_output"]
            calls = [ToolCall(f"call_{uuid.uuid4().hex[:8]}", c["name"], dict(c.get("input") or {}))
                     for c in out.get("tool_calls") or [] if c.get("name") in names]
            ans = out.get("answer")
            text = json.dumps(ans) if schema and ans is not None else (ans or "")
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
                           extra={"cost": d.get("total_cost_usd") or 0.0})
