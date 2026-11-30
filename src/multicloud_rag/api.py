"""HTTP API: /v1/answer for clients, /eval/trajectory for agent-eval-harness."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from . import telemetry
from .service import RagService
from .settings import Settings


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class EvalRequest(BaseModel):
    input: str = Field(min_length=1, max_length=2000)
    tools: list[dict[str, Any]] = Field(default_factory=list)


@lru_cache(maxsize=1)
def get_service() -> RagService:
    telemetry.configure()
    return RagService(Settings.from_env())


Service = Annotated[RagService, Depends(get_service)]

app = FastAPI(title="multicloud-rag", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/answer")
def answer(body: Question, service: Service) -> dict[str, Any]:
    result = service.answer(body.question)
    return {
        "answer": result.text,
        "refused": result.refused,
        "citations": [{"source_id": p.source_id, "title": p.title, "uri": p.uri} for p in result.citations],
        "backend": result.backend,
        "model": result.model,
        "usage": result.usage,
        "latency_ms": round(result.latency_ms, 1),
    }


@app.post("/eval/trajectory")
def trajectory(body: EvalRequest, service: Service) -> dict[str, Any]:
    """agent-eval-harness's HTTP agent contract: the run's output plus the tool calls it made."""
    result = service.answer(body.input)
    return {
        "output": result.text,
        "tool_calls": result.tool_calls,
        "model": result.model,
        "usage": result.usage,
        # A policy refusal is a normal, correct answer. "refusal" would mean the model itself
        # declined (a safety classifier), which agent-eval-harness counts as a failure.
        "stop_reason": "end_turn",
    }
