"""Vertex AI RAG Engine: retrieveContexts on a RAG corpus, through the REST API."""

from __future__ import annotations

import json
from typing import Any

from .base import Passage


class VertexRetriever:
    name = "vertex"

    def __init__(self, corpus: str, location: str, session: Any | None = None) -> None:
        """corpus is the full name: projects/<project>/locations/<location>/ragCorpora/<id>."""
        if session is None:
            import google.auth
            from google.auth.transport.requests import AuthorizedSession

            credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            session = AuthorizedSession(credentials)  # type: ignore[no-untyped-call]
        self._session = session
        self._corpus = corpus
        parent = corpus.split("/ragCorpora/")[0]
        self._url = f"https://{location}-aiplatform.googleapis.com/v1/{parent}:retrieveContexts"

    def search(self, query: str, k: int) -> list[Passage]:
        response = self._session.post(
            self._url,
            json={
                "vertex_rag_store": {"rag_resources": [{"rag_corpus": self._corpus}]},
                "query": {"text": query, "rag_retrieval_config": {"top_k": k}},
            },
            timeout=30,
        )
        response.raise_for_status()
        passages = []
        for ctx in response.json().get("contexts", {}).get("contexts", []):
            uri = ctx.get("sourceUri", "")
            # Files are uploaded with a JSON header line carrying the section's stable ID.
            meta, _, text = ctx.get("text", "").partition("\n")
            try:
                header: dict[str, Any] = json.loads(meta)
            except json.JSONDecodeError:
                header, text = {}, ctx.get("text", "")
            passages.append(
                Passage(
                    source_id=str(header.get("source_id", uri)),
                    title=str(header.get("title", ctx.get("sourceDisplayName", uri))),
                    text=text.strip(),
                    score=float(ctx.get("score", 1.0 - float(ctx.get("distance", 0.0)))),
                    uri=uri,
                )
            )
        return passages
