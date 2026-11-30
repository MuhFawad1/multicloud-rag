"""Configuration from environment variables (RAG_*), so one image runs on every cloud."""

from __future__ import annotations

import os
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Backend = Literal["local", "bedrock", "vertex", "databricks"]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Backend = "local"
    top_k: int = Field(default=4, ge=1, le=10)
    min_relevance: float = Field(default=0.12, ge=0.0, le=1.0)
    corpus_dir: str = "corpus"

    generator: Literal["gateway", "scripted"] = "scripted"
    gateway_url: str = "http://llm-gateway.llm-gateway.svc/v1"
    gateway_key_env: str = "RAG_GATEWAY_KEY"
    model: str = "claude-opus"  # a model alias defined in the gateway's config
    max_tokens: int = Field(default=600, ge=64, le=4096)

    aws_region: str = "us-east-1"
    bedrock_knowledge_base_id: str | None = None
    vertex_location: str = "europe-west4"
    vertex_rag_corpus: str | None = None
    databricks_vs_endpoint: str | None = None
    databricks_vs_index: str | None = None

    def require(self, field: str) -> str:
        value = getattr(self, field)
        if not value:
            raise ValueError(f"backend {self.backend} needs RAG_{field.upper()}")
        return str(value)

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ
        values = {name: env[f"RAG_{name.upper()}"] for name in cls.model_fields if f"RAG_{name.upper()}" in env}
        return cls.model_validate(values)
