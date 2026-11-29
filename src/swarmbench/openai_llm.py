"""OpenAI backend (Chat Completions), plus a hard session-wide spending cap usable with any backend.

The harness keeps conversations in one neutral shape (user / assistant turns whose content is a string or a
list of blocks: text, tool_use, tool_result). This module translates that shape to OpenAI's message format
on every call, and translates replies back, so patterns never see provider differences.
"""
from __future__ import annotations

import json
import threading

from .core import BudgetExceeded
from .llm import LLMResponse, ToolCall, Usage

# USD per 1M tokens: (input, cached input, output), Standard tier. Source: developers.openai.com/api/docs/pricing,
# read 2026-11-29. Flex tier is half these rates for the models that offer it.
OPENAI_PRICES = {
    "gpt-5-nano": (0.05, 0.005, 0.40),  # deprecated; shut down 2026-12-11
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-5.4-nano": (0.20, 0.02, 1.25),
    "gpt-5-mini": (0.25, 0.025, 2.00),
}
TIER_MULTIPLIER = {"default": 1.0, "auto": 1.0, "flex": 0.5}
# The harness's effort names mapped onto what the API accepts.
EFFORT = {"low": "low", "medium": "medium", "high": "high", "xhigh": "high", "max": "high", "minimal": "minimal"}


def _get(block, key, default=None):
    return block.get(key, default) if isinstance(block, dict) else getattr(block, key, default)


def to_openai_messages(system: str, messages: list) -> list[dict]:
    """Neutral conversation -> OpenAI Chat Completions messages."""
    out = [{"role": "developer", "content": system}] if system else []
    for m in messages:
        role, content = m["role"], m["content"]
        if isinstance(content, str):
            out.append({"role": "developer" if role == "system" else role, "content": content})
            continue
        if role == "assistant":
            text = "".join(_get(b, "text", "") for b in content if _get(b, "type") == "text")
            calls = [
                {"id": _get(b, "id"), "type": "function",
                 "function": {"name": _get(b, "name"), "arguments": json.dumps(_get(b, "input") or {})}}
                for b in content if _get(b, "type") == "tool_use"
            ]
            msg = {"role": "assistant", "content": text or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
            continue
        # user (or system) turn made of blocks: tool results must come first, straight after the assistant turn
        texts = []
        for b in content:
            kind = _get(b, "type")
            if kind == "tool_result":
                body = _get(b, "content", "")
                if not isinstance(body, str):
                    body = "".join(_get(x, "text", "") for x in body)
                out.append({"role": "tool", "tool_call_id": _get(b, "tool_use_id"), "content": body or "(empty)"})
            elif kind == "text":
                texts.append(_get(b, "text", ""))
        if texts:
            out.append({"role": "developer" if role == "system" else "user", "content": "\n\n".join(texts)})
    return out


def _strict_ok(schema) -> bool:
    """OpenAI strict structured output needs every object closed and every property required."""
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            props = schema.get("properties", {})
            if schema.get("additionalProperties") is not False or set(schema.get("required", [])) != set(props):
                return False
        return all(_strict_ok(v) for v in schema.values())
    if isinstance(schema, list):
        return all(_strict_ok(v) for v in schema)
    return True


class OpenAILLM:
    def __init__(self, service_tier: str = "default", max_output_tokens: int = 8000):
        from openai import OpenAI

        self.client = OpenAI(max_retries=5, timeout=600)  # reads OPENAI_API_KEY
        self.service_tier = service_tier
        self.max_output_tokens = max_output_tokens

    def price(self, model: str) -> tuple[float, float, float]:
        pin, pcache, pout = OPENAI_PRICES.get(model, (0.0, 0.0, 0.0))
        k = TIER_MULTIPLIER.get(self.service_tier, 1.0)
        return pin * k, pcache * k, pout * k

    def worst_case_cost(self, model, system, messages, tools) -> float:
        """Upper bound on one call's cost, used to reserve budget before the call is made."""
        chars = len(system) + len(json.dumps(messages, default=str)) + len(json.dumps(tools or [], default=str))
        pin, _, pout = self.price(model)
        return (chars / 3 * pin + self.max_output_tokens * pout) / 1e6  # ~4 chars/token in practice; /3 is conservative

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        kwargs: dict = dict(
            model=model,
            messages=to_openai_messages(system, messages),
            max_completion_tokens=min(max_tokens, self.max_output_tokens),
            reasoning_effort=EFFORT.get(effort, "medium"),
        )
        if self.service_tier != "default":
            kwargs["service_tier"] = self.service_tier
        if tools:
            kwargs["tools"] = [
                {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
                for t in tools
            ]
        if schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "schema": schema, "strict": _strict_ok(schema)},
            }
        resp = self.client.chat.completions.create(**kwargs)
        choice = resp.choices[0]
        msg = choice.message
        calls = []
        for tc in msg.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"_invalid_json": tc.function.arguments}
            calls.append(ToolCall(tc.id, tc.function.name, args if isinstance(args, dict) else {"value": args}))
        text = msg.content or ""
        raw = ([{"type": "text", "text": text}] if text else []) + [
            {"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls
        ]
        u = resp.usage
        cached = (u.prompt_tokens_details.cached_tokens or 0) if u.prompt_tokens_details else 0
        usage = Usage(input_tokens=u.prompt_tokens - cached, output_tokens=u.completion_tokens, cache_read_tokens=cached)
        pin, pcache, pout = self.price(model)
        cost = (usage.input_tokens * pin + cached * pcache + usage.output_tokens * pout) / 1e6
        stop = {"tool_calls": "tool_use", "stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}.get(
            choice.finish_reason, choice.finish_reason or "")
        if calls:
            stop = "tool_use"
        reasoning = (u.completion_tokens_details.reasoning_tokens or 0) if u.completion_tokens_details else 0
        return LLMResponse(raw or [{"type": "text", "text": ""}], text, calls, stop, usage, resp.model,
                           extra={"cost": cost, "reasoning_tokens": reasoning, "service_tier": getattr(resp, "service_tier", None)})


class SpendCap:
    """Wraps any backend with a hard dollar cap shared by every run in the session.

    Before each call it reserves that call's worst-case cost and refuses if spent + reserved would pass the
    cap; after the call it books the actual cost. Parallel agents therefore cannot overshoot together.
    """

    def __init__(self, llm, max_cost: float):
        self.llm, self.max_cost = llm, max_cost
        self.spent = self.reserved = 0.0
        self.calls = 0
        self.lock = threading.Lock()

    @property
    def exhausted(self) -> bool:
        with self.lock:
            return self.spent >= self.max_cost * 0.98

    def complete(self, *, model, system, messages, tools=None, **kw):
        estimate = self.llm.worst_case_cost(model, system, messages, tools)
        with self.lock:
            if self.spent + self.reserved + estimate > self.max_cost:
                raise BudgetExceeded(f"session spending cap of ${self.max_cost:.4f} reached (spent ${self.spent:.4f})")
            self.reserved += estimate
        try:
            resp = self.llm.complete(model=model, system=system, messages=messages, tools=tools, **kw)
        finally:
            with self.lock:
                self.reserved -= estimate
        with self.lock:
            self.spent += resp.extra.get("cost", 0.0)
            self.calls += 1
        return resp
