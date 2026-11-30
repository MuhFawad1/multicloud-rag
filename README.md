# multicloud-rag: one RAG service on Bedrock, Vertex AI and Databricks

[![CI](https://github.com/MuhFawad1/multicloud-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/MuhFawad1/multicloud-rag/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![OpenTelemetry GenAI](https://img.shields.io/badge/OpenTelemetry-GenAI%20conventions-425CC7)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A reference implementation** of retrieval-augmented generation that runs unchanged on
three clouds. It answers card and account questions for Harbor Bank, a fictional bank,
from its policy documents, with a citation for every statement. It refuses everything
else. One setting picks the retrieval backend:

- **Amazon Bedrock Knowledge Bases** on Amazon S3 Vectors
- **Vertex AI RAG Engine**
- **Databricks Mosaic AI Vector Search**

Generation always goes through [llm-gateway](https://github.com/MuhFawad1/llm-gateway),
which routes Claude across Bedrock, Vertex AI and the Claude API. Every change is gated
by an [agent-eval-harness](https://github.com/MuhFawad1/agent-eval-harness) suite.

```mermaid
flowchart LR
    C[client / agent-eval-harness] -->|/v1/answer<br/>/eval/trajectory| S[multicloud-rag]
    S -->|guardrails| S
    S -->|search_policies| R{RAG_BACKEND}
    R --> B[Bedrock Knowledge Base<br/>S3 Vectors]
    R --> V[Vertex AI RAG Engine]
    R --> D[Databricks Vector Search]
    R --> L[local TF-IDF<br/>CI and tests]
    S -->|OpenAI-compatible, team key| G[llm-gateway]
    G --> M1[Claude on Bedrock] & M2[Claude on Vertex AI] & M3[Claude API]
    S -.->|OTLP, GenAI conventions| T[(traces)]
```

## How a question is answered

1. **Guardrails.** Card numbers are removed from the question before it goes anywhere.
   Prompt-injection attempts are refused before retrieval.
2. **Retrieval** on the configured backend. Every backend returns the same section IDs
   ([ADR 0001](docs/adr/0001-one-interface-managed-retrieval.md)). Below a relevance
   threshold, the question is refused without a model call.
3. **Generation** through llm-gateway with a team key and the `claude-opus` alias. The
   gateway owns fallback, budgets and redaction
   ([ADR 0002](docs/adr/0002-generation-through-llm-gateway.md)).
4. **Citations** are mapped to section IDs, and citations that point at no source are
   dropped. Card numbers are removed from the answer too.

Each request is one trace: `invoke_agent`, `execute_tool search_policies` and
`chat <model>` spans with `gen_ai.*` attributes
([ADR 0005](docs/adr/0005-opentelemetry-genai.md)).

## What CI proves

| Job | Proves |
|---|---|
| Tests | 13 tests: the backends' request and response shapes, including Bedrock against botocore's service model; guardrails; span names and nesting; the API contracts |
| agent-eval-harness gate | the [policy suite](evals/suites/rag.yaml) passes 10/10 (3 critical scenarios). The same suite **fails** when the relevance threshold is removed, so the gate demonstrably catches regressions ([ADR 0003](docs/adr/0003-gated-by-agent-eval-harness.md)) |
| End to end | the service plus the real `llm-gateway:0.1.2` image with mock upstreams: the request reaches the alias's first target, sources travel with the question, the gateway counts the team's request, card numbers are redacted before they leave, refusals never reach the gateway |
| Infra | the Terraform for each cloud validates; Trivy finds nothing (two documented exceptions for a fictional, public corpus) |
| Image | builds, with no fixable HIGH or CRITICAL vulnerabilities |

Releases publish a multi-arch image signed with Sigstore (keyless), with an SBOM and
provenance: `ghcr.io/muhfawad1/multicloud-rag`.

## Run it

```bash
uv sync
make test                 # ruff, mypy --strict, pytest
make serve                # local retrieval, scripted generation, on :8080
curl -s localhost:8080/v1/answer -H 'content-type: application/json' \
  -d '{"question": "What is the foreign transaction fee?"}'
make e2e                  # the service and llm-gateway in Docker, then the end-to-end checks
```

On a cloud, set `RAG_BACKEND` and that backend's settings. Then set
`RAG_GENERATOR=gateway`, `RAG_GATEWAY_URL` and `RAG_GATEWAY_KEY`:

| Backend | Infrastructure | Settings |
|---|---|---|
| `bedrock` | [infra/aws](infra/aws/main.tf): docs bucket (KMS), S3 Vectors index, Knowledge Base, budget | `RAG_BEDROCK_KNOWLEDGE_BASE_ID`, `RAG_AWS_REGION` |
| `vertex` | [infra/gcp](infra/gcp/main.tf): docs bucket, RAG Engine corpus and files, budget | `RAG_VERTEX_RAG_CORPUS`, `RAG_VERTEX_LOCATION` |
| `databricks` | [infra/databricks](infra/databricks/main.tf): Vector Search endpoint and Delta Sync index | `RAG_DATABRICKS_VS_ENDPOINT`, `RAG_DATABRICKS_VS_INDEX` |

Run `make sections` first. It writes the corpus as one file per section for each
cloud's ingestion.

## Cost and tear-down

The live eval workflow runs the policy suite three times per scenario against real
backends. A backend runs only when its repository variables are set
([ADR 0004](docs/adr/0004-cost-guardrails.md)).

| Backend | Billed for | Demo pattern | Tear-down |
|---|---|---|---|
| Bedrock + S3 Vectors | storage, queries, tokens: no hourly capacity | weekly | `terraform -chdir=infra/aws destroy` |
| Vertex AI RAG Engine | its managed database while provisioned | on demand only, then torn down | `terraform -chdir=infra/gcp apply -var rag_db_tier=unprovisioned`, then `destroy` |
| Databricks Vector Search | nothing on Free Edition; endpoint hours on a paid workspace | weekly on Free Edition | `terraform -chdir=infra/databricks destroy` |
| Local, CI, end to end | nothing | every change | `docker compose -f deploy/compose/compose.yaml down` |

Every cloud stack carries a monthly budget alert, $15 by default.

**Live status:** not yet run against the clouds. The measured cost of each live run
will be recorded here. The CI identities for the live eval can come from the
GitHub OIDC modules in
[terraform-multicloud-modules](https://github.com/MuhFawad1/terraform-multicloud-modules).

## Design decisions

| ADR | Decision |
|---|---|
| [0001](docs/adr/0001-one-interface-managed-retrieval.md) | One interface over each cloud's managed retrieval service |
| [0002](docs/adr/0002-generation-through-llm-gateway.md) | Generate only through llm-gateway; retrieval stays in code for now |
| [0003](docs/adr/0003-gated-by-agent-eval-harness.md) | Every change is gated by the same agent-eval-harness suite |
| [0004](docs/adr/0004-cost-guardrails.md) | Cost guardrails for live demos |
| [0005](docs/adr/0005-opentelemetry-genai.md) | Trace with the OpenTelemetry GenAI semantic conventions |

## Layout

```text
src/multicloud_rag/
  retrieval/        bedrock, vertex, databricks and local backends behind one protocol
  generation.py     llm-gateway client, or the scripted stand-in
  service.py        guardrails, retrieval, generation, citations
  api.py            /v1/answer and /eval/trajectory (agent-eval-harness HTTP contract)
  telemetry.py      OpenTelemetry with GenAI conventions
corpus/             the fictional policy documents
evals/              agent-eval-harness suite and agent config
infra/              Terraform for AWS, Google Cloud and Databricks
deploy/compose/     the service with the real llm-gateway image, and end-to-end checks
scripts/            corpus export for each cloud's ingestion
```

## Roadmap

- First live runs on each backend, with measured cost per run recorded above.
- Model-driven retrieval (the model can search again) once llm-gateway translates
  tool calls for Claude targets.
- Hybrid retrieval (keyword plus vector) and a re-ranker, compared by the same suite.
- An LLM-judged groundedness rubric in the live eval, alongside the deterministic checks.
- A Helm chart, deployed by
  [gitops-argocd-fleet](https://github.com/MuhFawad1/gitops-argocd-fleet) next to
  llm-gateway.

## License

[MIT](LICENSE)
