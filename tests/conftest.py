from __future__ import annotations

from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from multicloud_rag import telemetry

ROOT = Path(__file__).resolve().parents[1]
SPANS = InMemorySpanExporter()
telemetry.configure(SPANS)


@pytest.fixture(autouse=True)
def repo_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    SPANS.clear()


@pytest.fixture
def spans() -> InMemorySpanExporter:
    return SPANS
