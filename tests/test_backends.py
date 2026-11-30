from __future__ import annotations

from typing import Any

import boto3
from botocore.stub import Stubber

from multicloud_rag.retrieval.bedrock import BedrockRetriever
from multicloud_rag.retrieval.databricks import DatabricksRetriever
from multicloud_rag.retrieval.local import LocalRetriever, load_sections
from multicloud_rag.retrieval.vertex import VertexRetriever


def test_local_sections_have_stable_ids_and_rank_the_answer_first() -> None:
    ids = {p.source_id for p in load_sections("corpus")}
    assert len(ids) == 15 and "international-fees#foreign-transaction-fee" in ids
    hits = LocalRetriever("corpus").search("express delivery replacement card cost", 3)
    assert hits[0].source_id == "lost-stolen-cards#replacement-cards"
    assert LocalRetriever("corpus").search("zebra quantum astrophysics", 3) == []


def test_bedrock_request_and_response_match_the_api_model() -> None:
    # Stubber validates both against botocore's Bedrock Agent Runtime service model.
    client = boto3.client(
        "bedrock-agent-runtime", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x"
    )
    stub = Stubber(client)
    stub.add_response(
        "retrieve",
        {
            "retrievalResults": [
                {
                    "content": {"text": "Card payments in a currency other than dollars carry a 2.75 percent fee."},
                    "location": {"type": "S3", "s3Location": {"uri": "s3://kb-docs/international-fees.md"}},
                    "score": 0.81,
                    "metadata": {
                        "source_id": "international-fees#foreign-transaction-fee",
                        "title": "Fees: Foreign transaction fee",
                    },
                }
            ]
        },
        {
            "knowledgeBaseId": "KB12345678",
            "retrievalQuery": {"text": "foreign fee"},
            "retrievalConfiguration": {"vectorSearchConfiguration": {"numberOfResults": 4}},
        },
    )
    with stub:
        [hit] = BedrockRetriever("KB12345678", "us-east-1", client=client).search("foreign fee", 4)
    assert hit.source_id == "international-fees#foreign-transaction-fee"
    assert hit.uri == "s3://kb-docs/international-fees.md" and hit.score == 0.81
    stub.assert_no_pending_responses()


class FakeSession:
    def __init__(self, body: dict[str, Any]) -> None:
        self.body, self.calls = body, []

    def post(self, url: str, json: dict[str, Any], timeout: int) -> Any:
        self.calls.append((url, json))
        body = self.body

        class Response:
            def raise_for_status(self) -> None: ...

            def json(self) -> dict[str, Any]:
                return body

        return Response()


def test_vertex_rag_engine_request_and_parsing() -> None:
    corpus = "projects/acme-ml-prod/locations/europe-west4/ragCorpora/123"
    session = FakeSession(
        {
            "contexts": {
                "contexts": [
                    {
                        "sourceUri": "gs://acme-rag/international-fees.md",
                        "text": '{"source_id": "international-fees#foreign-transaction-fee", "title": "Fees: Foreign"}\nA 2.75 percent fee.',
                        "score": 0.7,
                    }
                ]
            }
        }
    )
    [hit] = VertexRetriever(corpus, "europe-west4", session=session).search("foreign fee", 3)
    url, body = session.calls[0]
    assert (
        url
        == "https://europe-west4-aiplatform.googleapis.com/v1/projects/acme-ml-prod/locations/europe-west4:retrieveContexts"
    )
    assert body == {
        "vertex_rag_store": {"rag_resources": [{"rag_corpus": corpus}]},
        "query": {"text": "foreign fee", "rag_retrieval_config": {"top_k": 3}},
    }
    assert (hit.source_id, hit.text, hit.score) == (
        "international-fees#foreign-transaction-fee",
        "A 2.75 percent fee.",
        0.7,
    )


def test_databricks_vector_search_parsing() -> None:
    class Index:
        def similarity_search(self, **kwargs: Any) -> dict[str, Any]:
            assert kwargs == {"query_text": "fee", "columns": ["source_id", "title", "text", "uri"], "num_results": 2}
            return {"result": {"data_array": [["a#b", "A: B", "text", "/Volumes/x/a.md", 0.5]]}}

    class Client:
        def get_index(self, endpoint_name: str, index_name: str) -> Index:
            assert (endpoint_name, index_name) == ("rag", "main.rag.chunks_index")
            return Index()

    [hit] = DatabricksRetriever("rag", "main.rag.chunks_index", client=Client()).search("fee", 2)
    assert (hit.source_id, hit.uri, hit.score) == ("a#b", "/Volumes/x/a.md", 0.5)
