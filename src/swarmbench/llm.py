"""LLM backends. Everything above this file is provider-agnostic.

AnthropicLLM talks to the Claude API. FakeLLM is a deterministic offline stub
used to smoke-test the plumbing of every pattern without spending tokens.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

# USD per 1M tokens (input, output). Estimates for the cost column only.
PRICES = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
}
# Models that accept the server-side refusal fallback parameter.
FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


class ModelCallFailed(RuntimeError):
    """A model call produced no usable reply (usage limit, crash, lost connection). The whole run is invalid: no
    pattern or tool may turn this into something the agents see."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_write_tokens += other.cache_write_tokens

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens

    def cost(self, model: str) -> float:
        if model not in PRICES:
            return 0.0
        pin, pout = PRICES[model]
        return (
            self.input_tokens * pin
            + self.output_tokens * pout
            + self.cache_read_tokens * pin * 0.1
            + self.cache_write_tokens * pin * 1.25
        ) / 1e6


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class LLMResponse:
    raw_content: Any  # appended verbatim as the assistant turn (keeps thinking blocks intact)
    text: str
    tool_calls: list[ToolCall]
    stop_reason: str
    usage: Usage
    model: str = ""
    extra: dict = field(default_factory=dict)


class LLM(Protocol):
    def complete(self, *, model: str, system: str, messages: list, tools: list | None = None,
                 schema: dict | None = None, effort: str = "medium", max_tokens: int = 16000) -> LLMResponse: ...


class AnthropicLLM:
    def __init__(self, fallbacks: bool = False):
        import anthropic

        # Credentials resolve from ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN / `ant auth login` profile.
        self.client = anthropic.Anthropic(max_retries=5)
        self.fallbacks = fallbacks

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        output_config: dict = {"effort": effort}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        kwargs: dict = dict(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            output_config=output_config,
            cache_control={"type": "ephemeral"},  # agent loops resend a growing prefix
        )
        if tools:
            kwargs["tools"] = tools
        if self.fallbacks and model in FALLBACK_MODELS:
            # On a safety-classifier decline the API reruns the request on a fallback model.
            # The serving model is recorded in the trace so such runs can be filtered out.
            resp = self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
            )
        else:
            resp = self.client.messages.create(**kwargs)
        u = resp.usage
        return LLMResponse(
            raw_content=resp.content,
            text="".join(b.text for b in resp.content if b.type == "text"),
            tool_calls=[ToolCall(b.id, b.name, dict(b.input)) for b in resp.content if b.type == "tool_use"],
            stop_reason=resp.stop_reason or "",
            usage=Usage(
                u.input_tokens or 0,
                u.output_tokens or 0,
                getattr(u, "cache_read_input_tokens", 0) or 0,
                getattr(u, "cache_creation_input_tokens", 0) or 0,
            ),
            model=resp.model,
        )


def _fake_value(schema: dict, boolean: bool = True) -> Any:
    if "enum" in schema:
        return schema["enum"][0]
    t = schema.get("type")
    if t == "object":
        return {k: _fake_value(v, boolean) for k, v in schema.get("properties", {}).items()}
    if t == "array":
        return [_fake_value(schema.get("items", {"type": "string"}), boolean)]
    if t == "integer":
        return 0
    if t == "number":
        return 0.0
    if t == "boolean":
        return boolean
    return "fake"


class FakeLLM:
    """Offline stub: calls every offered tool once, then answers (schema-conforming if asked).

    `boolean` is the value it gives every boolean field, so tests can drive both the
    "approved / done" and the "rejected / keep going" branch of each pattern.
    """

    def __init__(self, boolean: bool = True, skip_tools: tuple = ("run_python",)):
        self._n = 0
        self.boolean = boolean
        self.skip_tools = skip_tools

    def complete(self, *, model, system, messages, tools=None, schema=None, effort="medium", max_tokens=16000):
        seen_results = any(
            isinstance(m["content"], list)
            and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])
            for m in messages
            if m["role"] == "user"
        )
        usage = Usage(input_tokens=len(json.dumps(messages, default=str)) // 4, output_tokens=20)
        tools = [t for t in tools or [] if t["name"] not in self.skip_tools]
        if tools and not seen_results:
            calls = []
            for t in tools:
                self._n += 1
                calls.append(ToolCall(f"fake_{self._n}", t["name"], _fake_value(t["input_schema"])))
            raw = [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.input} for c in calls]
            return LLMResponse(raw, "", calls, "tool_use", usage, model)
        text = json.dumps(_fake_value(schema, self.boolean)) if schema else "fake answer"
        return LLMResponse([{"type": "text", "text": text}], text, [], "end_turn", usage, model)
