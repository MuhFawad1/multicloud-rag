"""Pick a retrieval backend from settings."""

from __future__ import annotations

from ..settings import Settings
from .base import Passage, Retriever

__all__ = ["Passage", "Retriever", "build_retriever"]


def build_retriever(settings: Settings) -> Retriever:
    backend = settings.backend
    if backend == "bedrock":
        from .bedrock import BedrockRetriever

        return BedrockRetriever(settings.require("bedrock_knowledge_base_id"), settings.aws_region)
    if backend == "vertex":
        from .vertex import VertexRetriever

        return VertexRetriever(settings.require("vertex_rag_corpus"), settings.vertex_location)
    if backend == "databricks":
        from .databricks import DatabricksRetriever

        return DatabricksRetriever(settings.require("databricks_vs_endpoint"), settings.require("databricks_vs_index"))
    from .local import LocalRetriever

    return LocalRetriever(settings.corpus_dir)
