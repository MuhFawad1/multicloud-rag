"""Stemmed TF-IDF over the corpus files: no cloud, used in tests and CI."""

from __future__ import annotations

import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from ..text import analyzer
from .base import Passage


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def load_sections(root: str | Path) -> list[Passage]:
    """One passage per '## ' section; source_id is '<file>#<section-slug>' on every backend."""
    passages: list[Passage] = []
    for path in sorted(Path(root).glob("*.md")):
        doc, section = path.stem, None
        lines: list[str] = []
        doc_title = doc
        for line in [*path.read_text().splitlines(), "## "]:
            if line.startswith("# "):
                doc_title = line[2:].strip()
            elif line.startswith("## "):
                body = " ".join(x.strip() for x in lines if x.strip())
                if section and body:
                    passages.append(Passage(f"{doc}#{_slug(section)}", f"{doc_title}: {section}", body, 0.0, path.name))
                section, lines = line[3:].strip(), []
            elif section is not None:
                lines.append(line)
    if not passages:
        raise FileNotFoundError(f"no corpus sections in {root}")
    return passages


class LocalRetriever:
    name = "local"

    def __init__(self, corpus_dir: str | Path) -> None:
        self._passages = load_sections(corpus_dir)
        self._vectorizer = TfidfVectorizer(analyzer=analyzer, sublinear_tf=True)
        self._matrix = self._vectorizer.fit_transform([f"{p.title} {p.text}" for p in self._passages])

    def search(self, query: str, k: int) -> list[Passage]:
        scores = linear_kernel(self._vectorizer.transform([query]), self._matrix).ravel()
        return [
            Passage(p.source_id, p.title, p.text, float(scores[i]), p.uri)
            for i in scores.argsort()[::-1][:k]
            if scores[i] > 0
            for p in [self._passages[i]]
        ]
