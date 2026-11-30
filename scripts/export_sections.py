"""Write the corpus as one file per section for each cloud's ingestion, keeping source IDs stable.

build/sections/aws/<id>.md (+ .metadata.json)   Bedrock Knowledge Base S3 data source
build/sections/vertex/<id>.txt                  RAG Engine files, first line a JSON header
build/sections/databricks/sections.jsonl        rows for the Vector Search source table
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from multicloud_rag.retrieval.local import load_sections


def main(corpus: str = "corpus", out: str = "build/sections") -> None:
    root = Path(out)
    shutil.rmtree(root, ignore_errors=True)
    for sub in ("aws", "vertex", "databricks"):
        (root / sub).mkdir(parents=True)
    rows = []
    for p in load_sections(corpus):
        name = p.source_id.replace("#", "__")
        (root / "aws" / f"{name}.md").write_text(f"{p.title}\n\n{p.text}\n")
        meta = {"metadataAttributes": {"source_id": p.source_id, "title": p.title}}
        (root / "aws" / f"{name}.md.metadata.json").write_text(json.dumps(meta))
        header = json.dumps({"source_id": p.source_id, "title": p.title})
        (root / "vertex" / f"{name}.txt").write_text(f"{header}\n{p.text}\n")
        rows.append({"source_id": p.source_id, "title": p.title, "text": p.text, "uri": p.uri})
    (root / "databricks" / "sections.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"exported {len(rows)} sections to {root}")


if __name__ == "__main__":
    main(*sys.argv[1:])
