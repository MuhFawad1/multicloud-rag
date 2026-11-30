"""One interface over every retrieval backend."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Passage:
    source_id: str  # stable ID of the document section, the same on every backend
    title: str
    text: str
    score: float
    uri: str = ""


class Retriever(Protocol):
    name: str

    def search(self, query: str, k: int) -> list[Passage]: ...
