import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

# Isolate test database before importing app modules.
_TEST_DIR = tempfile.mkdtemp(prefix="energy-rag-test-")
os.environ.setdefault("APP_DB_PATH", str(Path(_TEST_DIR) / "test.db"))
os.environ.setdefault("POLICY_DIR", str(ROOT / "data" / "policies"))
os.environ.setdefault("GOLDEN_PATH", str(ROOT / "data" / "golden_set.jsonl"))
os.environ.setdefault("ADMIN_PASSWORD", "Admin@12345")
os.environ.setdefault("AUTH_SECRET", "test-secret")

import pytest

from backend.app.db import init_db
from backend.app.services.knowledge import count_documents, ingest_directory


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    init_db()
    if count_documents() == 0:
        ingest_directory()
    yield
