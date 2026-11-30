"""The model call: always through llm-gateway, or a scripted stand-in offline."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from .telemetry import tracer
from .text import terms


@dataclass(frozen=True)
class Generation:
    text: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)


class Generator(Protocol):
    def generate(self, system: str, question: str) -> Generation: ...


class GatewayGenerator:
    """llm-gateway's OpenAI-compatible API, so the gateway applies its routing, fallback
    across Claude on Bedrock, Vertex AI and the Claude API, team budgets and PII redaction."""

    def __init__(self, base_url: str, api_key: str, model: str, max_tokens: int, client: Any | None = None) -> None:
        if client is None:
            from openai import OpenAI

            client = OpenAI(base_url=base_url, api_key=api_key, max_retries=0)  # the gateway retries
        self._client, self._model, self._max_tokens = client, model, max_tokens

    @classmethod
    def from_env(cls, base_url: str, key_env: str, model: str, max_tokens: int) -> GatewayGenerator:
        key = os.environ.get(key_env)
        if not key:
            raise ValueError(f"set {key_env} to the team's llm-gateway key")
        return cls(base_url, key, model, max_tokens)

    def generate(self, system: str, question: str) -> Generation:
        with tracer().start_as_current_span(f"chat {self._model}") as span:
            span.set_attributes(
                {
                    "gen_ai.operation.name": "chat",
                    "gen_ai.provider.name": "llm-gateway",
                    "gen_ai.request.model": self._model,
                    "gen_ai.request.max_tokens": self._max_tokens,
                }
            )
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": question}],
                max_tokens=self._max_tokens,
            )
            usage = {
                "input_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                "output_tokens": getattr(response.usage, "completion_tokens", 0) or 0,
            }
            span.set_attributes(
                {
                    "gen_ai.response.model": response.model,
                    "gen_ai.usage.input_tokens": usage["input_tokens"],
                    "gen_ai.usage.output_tokens": usage["output_tokens"],
                }
            )
            return Generation(response.choices[0].message.content or "", response.model, usage)


class ScriptedGenerator:
    """Deterministic stand-in: quotes the relevant sentences of the best-matching sources and
    cites them, as the system prompt asks a real model to. Tests the pipeline, not answer
    quality (docs/adr/0003)."""

    model = "scripted"

    def generate(self, system: str, question: str) -> Generation:
        with tracer().start_as_current_span("chat scripted") as span:
            span.set_attributes({"gen_ai.operation.name": "chat", "gen_ai.request.model": self.model})
            sources = re.findall(r"^\[(\d+)\] ([^:\n]+: [^:\n]+): (.+)$", system, re.MULTILINE)
            q = set(terms(question))
            overlaps = [len(q & set(terms(f"{title} {text}"))) for _, title, text in sources]
            best = max(overlaps, default=0)
            parts: list[str] = []
            for (number, _, text), n in zip(sources, overlaps, strict=True):
                if best and n >= max(1, best - 1) and len(parts) < 2:
                    sentences = re.split(r"(?<=\.) ", text)
                    relevant = [s for s in sentences if q & set(terms(s))][:3] or sentences[:1]
                    parts.append(" ".join(relevant) + f" [{number}]")
            return Generation(" ".join(parts) or "I can't help with that from our policies.", self.model)
