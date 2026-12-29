"""The shared harness: Context (budget, usage, tracing), Agent (tool loop), Tool.

Patterns are built only from these pieces, so differences in results come from
the architecture rather than from differing plumbing.
"""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .llm import LLM, LLMResponse, ModelCallFailed, ToolCall, Usage
from .task import extract_json
from .workspace import Workspace

STR = {"type": "string"}
INT = {"type": "integer"}
BOOL = {"type": "boolean"}


def ARR(items: dict) -> dict:
    return {"type": "array", "items": items}


def enum(*values: str) -> dict:
    return {"type": "string", "enum": list(values)}


def obj(**props: dict) -> dict:
    """JSON schema for an object with all properties required (structured-output friendly)."""
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def _read_range(ws: Workspace, a: dict) -> str:
    text = ws.read(a["path"])
    if a.get("start_line") is None and a.get("end_line") is None:
        return text
    lines = text.splitlines()
    lo = max(1, int(a.get("start_line") or 1))
    hi = min(len(lines), int(a.get("end_line") or len(lines)))
    body = "\n".join(f"{n}: {lines[n - 1]}" for n in range(lo, hi + 1))
    return f"[{a['path']}: lines {lo}-{hi} of {len(lines)}]\n{body}"


SERIAL = {"write_file", "run_python", "send_message", "spawn_teammate"}  # calls whose order in a reply matters
_edit_lock = threading.Lock()


def _write_or_edit(ws: Workspace, a: dict) -> str:
    # Tool calls in one reply, and agents sharing a workspace, run at the same time. Without the lock, two edits to
    # one file both start from the same text and the second silently undoes the first.
    with _edit_lock:
        return _write_or_edit_unlocked(ws, a)


def _write_or_edit_unlocked(ws: Workspace, a: dict) -> str:
    if a.get("old") is None:
        ws.write(a["path"], a["content"])
        return f"wrote {a['path']}"
    text = ws.read(a["path"])
    n = text.count(a["old"])
    if n != 1:
        return f"not changed: `old` must occur exactly once in {a['path']}, found {n} times"
    ws.write(a["path"], text.replace(a["old"], a["content"], 1))
    return f"edited {a['path']}"


class BudgetExceeded(Exception):
    pass


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    fn: Callable[[dict], str]

    def spec(self) -> dict:
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


@dataclass
class Config:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    budget_tokens: int = 2_000_000  # hard cap on total tokens processed per run
    max_turns: int = 40  # per agent conversation
    max_parallel: int = 6
    tool_output_limit: int = 20_000
    # Large-repository mode (SWE-bench): read_file takes an optional line range, and write_file an optional exact
    # `old` text to replace, so agents can work on files longer than the tool output limit. Same tool names, so
    # every pattern's tool permissions are unchanged.
    large_files: bool = False


class Context:
    def __init__(self, llm: LLM, config: Config, workspace: Workspace, trace_file: Path | None = None):
        self.llm = llm
        self.config = config
        self.workspace = workspace
        self.trace_file = trace_file
        self.usage = Usage()
        self.cost = 0.0
        self.calls = 0
        self.agents = 0
        self._lock = threading.Lock()

    # -- building blocks for patterns ------------------------------------
    def agent(self, name: str, system: str, tools: list[Tool] | None = None, tier: str = "lead",
              workspace: Workspace | None = None) -> "Agent":
        """New agent with a fresh context. tools=None gives the standard workspace tools; [] gives none."""
        with self._lock:
            self.agents += 1
        if tools is None:
            tools = self.tools(workspace)
        return Agent(self, name, system, tools, tier)

    def tools(self, workspace: Workspace | None = None) -> list[Tool]:
        ws = workspace or self.workspace
        read = Tool("read_file", "Read a text file from the working directory.", obj(path=STR), lambda a: ws.read(a["path"]))
        write = Tool("write_file", "Create or overwrite a text file in the working directory.",
                     obj(path=STR, content=STR), lambda a: (ws.write(a["path"], a["content"]), f"wrote {a['path']}")[1])
        if self.config.large_files:
            read = Tool("read_file", "Read a text file from the working directory. For a long file, pass start_line and "
                        "end_line (1-based, inclusive) to read that range with line numbers.",
                        {"type": "object", "properties": {"path": STR, "start_line": INT, "end_line": INT},
                         "required": ["path"], "additionalProperties": False}, lambda a: _read_range(ws, a))
            write = Tool("write_file", "Create or overwrite a text file in the working directory. To change part of an "
                         "existing file, pass `old`: its single exact occurrence in the file is replaced by `content`, "
                         "and the rest of the file is kept.",
                         {"type": "object", "properties": {"path": STR, "content": STR, "old": STR},
                          "required": ["path", "content"], "additionalProperties": False}, lambda a: _write_or_edit(ws, a))
        return [
            Tool("list_files", "List all files in the working directory.", obj(), lambda a: "\n".join(ws.list()) or "(empty)"),
            read,
            write,
            Tool("run_python", "Run a Python script (cwd = working directory, 60s timeout). Returns exit code, stdout, stderr.",
                 obj(code=STR), lambda a: ws.run_python(a["code"])),
        ]

    def parallel(self, thunks: list[Callable[[], object]]) -> list:
        """Run callables concurrently, results in order. Exceptions propagate."""
        if len(thunks) <= 1:
            return [t() for t in thunks]
        with ThreadPoolExecutor(max_workers=self.config.max_parallel) as ex:
            return list(ex.map(lambda t: t(), thunks))

    def log(self, kind: str, **data) -> None:
        if not self.trace_file:
            return
        line = json.dumps({"t": round(time.time(), 3), "kind": kind, **data}, default=str)
        with self._lock:
            with open(self.trace_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")

    # -- used by Agent ----------------------------------------------------
    def complete(self, agent: str, tier: str, **kw) -> LLMResponse:
        with self._lock:
            if self.usage.total >= self.config.budget_tokens:
                raise BudgetExceeded(f"token budget of {self.config.budget_tokens} exhausted")
        model = self.config.model  # one model and effort for every agent in every pattern; tier is only a trace label
        t0 = time.time()
        resp = self.llm.complete(model=model, effort=self.config.effort, **kw)
        with self._lock:
            self.usage.add(resp.usage)
            self.cost += resp.extra["cost"] if "cost" in resp.extra else resp.usage.cost(model)
            self.calls += 1
        self.log("llm", agent=agent, tier=tier, model=model, served_by=resp.model, stop=resp.stop_reason,
                 tokens_in=resp.usage.input_tokens + resp.usage.cache_read_tokens + resp.usage.cache_write_tokens,
                 tokens_out=resp.usage.output_tokens, seconds=round(time.time() - t0, 2), cost=resp.extra.get("cost"), rejected=resp.extra.get("rejected", 0),
                 text=resp.text[:2000], tools=[{"name": c.name, "input": c.input} for c in resp.tool_calls])
        return resp


class Agent:
    """One conversation with a model, running tools until it produces a final message."""

    def __init__(self, ctx: Context, name: str, system: str, tools: list[Tool], tier: str = "lead"):
        self.ctx = ctx
        self.name = name
        self.system = system
        self.tools = {t.name: t for t in tools}
        self.tier = tier
        self.messages: list = []
        self._end_requested = False

    def send(self, prompt: str, schema: dict | None = None) -> str:
        """Add a user message to this agent's conversation and run to its final text."""
        self.messages.append({"role": "user", "content": prompt})
        specs = [t.spec() for t in self.tools.values()] or None
        text = ""
        for turn in range(self.ctx.config.max_turns + 1):
            resp = self.ctx.complete(self.name, self.tier, system=self.system, messages=self.messages,
                                     tools=specs, schema=schema)
            self.messages.append({"role": "assistant", "content": resp.raw_content})
            text = resp.text or text
            if resp.stop_reason == "pause_turn":
                continue
            if resp.stop_reason != "tool_use" or not resp.tool_calls:
                if resp.stop_reason in ("refusal", "max_tokens"):
                    self.ctx.log("warning", agent=self.name, stop=resp.stop_reason)
                return resp.text
            if any(c.name in SERIAL or c.name.startswith("task_") for c in resp.tool_calls):
                results = [self._execute(c) for c in resp.tool_calls]  # in order: a later call may need an earlier one
            else:
                results = self.ctx.parallel([lambda c=c: self._execute(c) for c in resp.tool_calls])
            if turn == self.ctx.config.max_turns - 1:
                results.append({"type": "text", "text": "Turn limit reached. Give your final answer now; do not call more tools."})
            self.messages.append({"role": "user", "content": results})
            if self._end_requested:  # a tool asked to hand control back to the pattern right after its result
                self._end_requested = False
                return text
        self.ctx.log("warning", agent=self.name, stop="max_turns")
        return text

    run = send

    def end_turn(self) -> None:
        """Called from inside a tool: stop this agent's loop once the current tool results are recorded.

        The conversation ends on the tool results, so it can be continued later with send(),
        or its messages handed to another agent (as in a handoff).
        """
        self._end_requested = True

    def ask_json(self, prompt: str, schema: dict) -> dict:
        """Like send(), but the final message is constrained to `schema` and returned parsed."""
        return extract_json(self.send(prompt, schema)) or {}

    def _execute(self, call: ToolCall) -> dict:
        tool = self.tools.get(call.name)
        error = False
        try:
            out = tool.fn(call.input) if tool else f"Error: unknown tool {call.name}. Your tools are: {', '.join(self.tools)}"
            error = tool is None
        except (BudgetExceeded, ModelCallFailed):
            raise
        except Exception as e:  # tool errors go back to the model, not up the stack
            out, error = f"Error: {type(e).__name__}: {e}", True
        out = str(out) or "(empty)"
        limit = self.ctx.config.tool_output_limit
        if len(out) > limit:
            out = out[:limit] + f"\n[truncated {len(out) - limit} chars]"
        self.ctx.log("tool", agent=self.name, tool=call.name, error=error, output=out[:1000])
        block = {"type": "tool_result", "tool_use_id": call.id, "content": out}
        if error:
            block["is_error"] = True
        return block
