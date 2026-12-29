"""Application configuration loaded from environment variables."""
import os
from pathlib import Path

# Repo root when running from source: <repo>/backend/app/config.py -> <repo>
PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(PROJECT_ROOT / "data")))
POLICY_DIR = Path(os.getenv("POLICY_DIR", str(DATA_DIR / "policies")))
DB_PATH = Path(os.getenv("APP_DB_PATH", str(DATA_DIR / "app.db")))
GOLDEN_PATH = Path(os.getenv("GOLDEN_PATH", str(DATA_DIR / "golden_set.jsonl")))

AUTH_SECRET = os.getenv("AUTH_SECRET", "change-me-in-production")
TOKEN_TTL_SECONDS = int(os.getenv("TOKEN_TTL_SECONDS", "86400"))

# Optional bootstrap admin (enterprise deployments can either set these env vars
# or complete the first-run setup page in the browser). No default password is shipped.
DEFAULT_ADMIN_USER = os.getenv("ADMIN_USERNAME", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
DEFAULT_ORGANIZATION = os.getenv("ORGANIZATION_NAME", "能源企业安全合规知识库")

# OpenAI-compatible optional LLM. When empty, the system uses extractive answers.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "20"))

# Retrieval configuration
RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "5"))
REFUSAL_THRESHOLD = float(os.getenv("REFUSAL_THRESHOLD", "0.32"))
MAX_EVIDENCE_CLAUSES = int(os.getenv("MAX_EVIDENCE_CLAUSES", "3"))

APP_NAME = "能源企业安全合规知识库问答系统"
APP_VERSION = "1.1.0"
