# ADR 0004: Cost guardrails for live demos

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

This is a public reference implementation with a small live-demo budget. Some managed
retrieval services bill per request; others bill for capacity while it exists, used or
not. A forgotten demo stack must not run up a bill.

## Decision

| Backend | Billed for | How the demo runs |
|---|---|---|
| Bedrock Knowledge Bases + S3 Vectors | vector storage, queries, embedding tokens at ingestion, model tokens | kept up; weekly live eval |
| Vertex AI RAG Engine (RagManagedDb, basic tier) | the managed database while provisioned, plus embeddings and queries | **ephemeral**: apply, ingest, evaluate, then `rag_db_tier = "unprovisioned"` and destroy |
| Databricks Vector Search | an endpoint while it exists on a paid workspace; nothing on Free Edition | Free Edition; weekly live eval |

- Every Terraform stack has a monthly budget alert (default $15) at 80% of actual and
  100% of forecast spend: `aws_budgets_budget` and `google_billing_budget`. Databricks
  Free Edition has no bill to watch.
- Buckets use `force_destroy`, so `terraform destroy` leaves nothing behind.
- The live-eval workflow runs a backend only when its repository variables exist. The
  Vertex AI job runs only when someone starts it by hand.
- No credentials in the repository. CI uses GitHub OIDC into AWS and Google Cloud, and
  a service principal for Databricks.

## Consequences

- Until a cloud is configured, the live eval costs nothing, because it does not run.
- Measured costs per live run will be recorded in the README after the first runs,
  instead of estimates.
- The Vertex AI live eval needs a manual apply and destroy around it. That is a
  deliberate step, not an oversight.
