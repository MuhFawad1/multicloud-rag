"""Databricks Mosaic AI Vector Search: a Delta Sync index with managed embeddings."""

from __future__ import annotations

from typing import Any

from .base import Passage


class DatabricksRetriever:
    name = "databricks"

    def __init__(self, endpoint: str, index: str, client: Any | None = None) -> None:
        if client is None:
            from databricks.vector_search.client import VectorSearchClient

            client = VectorSearchClient(disable_notice=True)
        self._index = client.get_index(endpoint_name=endpoint, index_name=index)

    def search(self, query: str, k: int) -> list[Passage]:
        result = self._index.similarity_search(
            query_text=query, columns=["source_id", "title", "text", "uri"], num_results=k
        )
        return [
            Passage(source_id=r[0], title=r[1], text=r[2], uri=r[3], score=float(r[4]))
            for r in result.get("result", {}).get("data_array", [])
        ]
