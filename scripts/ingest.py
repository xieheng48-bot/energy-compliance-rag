"""Ingest policy files into the local knowledge base.

Usage:
    python scripts/ingest.py                # ingest data/policies
    python scripts/ingest.py path/to/file   # ingest one file
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.db import init_db  # noqa: E402
from backend.app.services.knowledge import ingest_directory, ingest_document  # noqa: E402
from backend.app.services.parser import parse_file  # noqa: E402


def main():
    init_db()
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        meta, body = parse_file(path)
        meta.setdefault("doc_id", path.stem)
        meta.setdefault("title", path.stem)
        meta.setdefault("source", path.name)
        print(ingest_document(meta, body))
    else:
        for item in ingest_directory():
            print(item)


if __name__ == "__main__":
    main()
