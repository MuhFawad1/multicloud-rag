"""Amazon Bedrock Knowledge Bases (vector store: Amazon S3 Vectors), through the Retrieve API."""

from __future__ import annotations

from typing import Any

from .base import Passage


class BedrockRetriever:
    name = "bedrock"

    def __init__(self, knowledge_base_id: str, region: str, client: Any | None = None) -> None:
        if client is None:
            import boto3

            client = boto3.client("bedrock-agent-runtime", region_name=region)
        self._client = client
        self._kb = knowledge_base_id

    def search(self, query: str, k: int) -> list[Passage]:
        response = self._client.retrieve(
            knowledgeBaseId=self._kb,
            retrievalQuery={"text": query},
            retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": k}},
        )
        passages = []
        for result in response.get("retrievalResults", []):
            metadata = result.get("metadata", {})
            uri = result.get("location", {}).get("s3Location", {}).get("uri", "")
            passages.append(
                Passage(
                    source_id=str(metadata.get("source_id", uri)),
                    title=str(metadata.get("title", uri.rsplit("/", 1)[-1])),
                    text=result["content"]["text"],
                    score=float(result.get("score", 0.0)),
                    uri=uri,
                )
            )
        return passages
