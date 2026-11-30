# ADR 0005: Trace with the OpenTelemetry GenAI semantic conventions

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

The service runs on three clouds and should send traces to whatever each team uses:
CloudWatch through the ADOT collector, Cloud Trace, Datadog, Grafana Tempo. A
vendor-specific tracing SDK would tie it to one backend.

## Decision

- OpenTelemetry SDK, exported over OTLP/HTTP when `OTEL_EXPORTER_OTLP_ENDPOINT` is set.
- Span names and attributes follow the GenAI semantic conventions:

  | Span | Attributes |
  |---|---|
  | `invoke_agent multicloud-rag` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name`, refusal and citation counts |
  | `execute_tool search_policies` | `gen_ai.tool.name`, `rag.backend`, `rag.top_k`, result count |
  | `chat <model>` | `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens` / `output_tokens` |

- Spans carry no question or answer text by default; customer text stays out of
  tracing backends.

## Consequences

- One dashboard query works for every backend: latency per `rag.backend`, tokens per
  model, refusal rate.
- A test asserts span names, nesting and attributes with the in-memory exporter.
