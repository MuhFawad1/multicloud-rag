# ADR 0001: One interface over each cloud's managed retrieval service

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Teams on AWS, Google Cloud and Databricks each have a managed retrieval service, and
each is the path of least resistance inside its own platform: identity, network
controls, billing, support. A single self-hosted vector database on every cloud would
be one more stateful system to patch, back up and scale. It would also sit outside
each platform's governance.

## Decision

- One `Retriever` protocol (`search(query, k) -> [Passage]`), four implementations:
  - Bedrock Knowledge Bases on Amazon S3 Vectors, through the Retrieve API.
  - Vertex AI RAG Engine, through `retrieveContexts`.
  - Databricks Mosaic AI Vector Search, a Delta Sync index with managed embeddings.
  - A local stemmed TF-IDF index, for tests and CI.
- `RAG_BACKEND` selects one at start-up. The image, the API, the prompt and the
  evaluation suite are identical.
- Every backend returns the same `source_id` for the same policy section.
  `scripts/export_sections.py` writes one file per section for each ingestion path:
  - a `.metadata.json` sidecar for Bedrock
  - a JSON header line for RAG Engine
  - a column for Databricks

  Chunking is off, or one chunk per section. Citations and the evaluation's expected
  sources therefore mean the same thing everywhere.
- On Bedrock, S3 Vectors rather than OpenSearch Serverless. It bills for storage and
  queries, with no always-on capacity (ADR 0004).

## Consequences

- Switching or adding a cloud is a settings change plus one adapter. The suite proves
  that the new backend meets the same bar.
- The adapters are tested offline. The Bedrock adapter runs against botocore's
  `Stubber`, which validates request and response against the real service model. The
  Vertex AI and Databricks adapters run against fakes that pin the request shape.
  Live correctness is the weekly live eval's job.
- Embedding models differ per cloud (Titan v2, text-embedding-005, GTE-large), so
  retrieval scores are not comparable across backends. The refusal threshold is a
  setting per deployment.
