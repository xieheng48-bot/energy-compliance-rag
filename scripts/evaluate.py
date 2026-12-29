"""Run the golden-set evaluation and print metrics."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.db import init_db  # noqa: E402
from backend.app.services.knowledge import count_documents, ingest_directory  # noqa: E402
from backend.app.services.evaluator import run_evaluation  # noqa: E402


def main():
    init_db()
    if count_documents() == 0:
        ingest_directory()
    result = run_evaluation(save=True)
    print(json.dumps({"run_id": result["run_id"], "metrics": result["metrics"]}, ensure_ascii=False, indent=2))
    failed = [d for d in result["details"] if not d["passed"]]
    if failed:
        print("\nFailed cases:")
        print(json.dumps(failed, ensure_ascii=False, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
