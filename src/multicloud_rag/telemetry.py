"""OpenTelemetry tracing with the GenAI semantic conventions.

Spans: invoke_agent (one per question), execute_tool for each retrieval, and chat for
each model call, with gen_ai.* attributes (operation, provider, model, token usage).
Exported over OTLP/HTTP when OTEL_EXPORTER_OTLP_ENDPOINT is set.
"""

from __future__ import annotations

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter

SERVICE = "multicloud-rag"
_configured = False


def configure(exporter: SpanExporter | None = None) -> None:
    """Install a tracer provider once; tests pass an in-memory exporter."""
    global _configured
    if _configured:
        return
    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE}))
    if exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(exporter))
    elif os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _configured = True


def tracer() -> trace.Tracer:
    return trace.get_tracer(SERVICE)
