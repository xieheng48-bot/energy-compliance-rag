"""Golden-set evaluation and regression metrics."""
import json
from typing import Dict, List, Optional

from ..config import GOLDEN_PATH
from ..db import get_conn, utc_now
from .rag import answer_question


def load_golden_set(path=GOLDEN_PATH) -> List[Dict]:
    cases = []
    if not path.exists():
        return cases
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def run_evaluation(as_of: Optional[str] = None, save: bool = True) -> Dict:
    cases = load_golden_set()
    details = []
    answerable_total = answerable_retrieval = answerable_citation = 0
    refusal_total = refusal_correct = 0
    e2e_pass = 0
    latencies = []

    for idx, case in enumerate(cases, 1):
        question = case["question"]
        expected_behavior = case.get("expected_behavior", "answer")
        expected_doc = case.get("expected_doc_id")
        expected_clause = case.get("expected_clause")
        expected_version = case.get("expected_version")
        use_as_of = case.get("as_of") or as_of
        res = answer_question(
            question,
            site=case.get("site"),
            specialty=case.get("specialty"),
            as_of=use_as_of,
            username="evaluator",
            log=False,
        )
        latencies.append(res["latency_ms"])
        retrieved = res.get("_retrieved", [])

        def pair_match(doc_id, clause_no, version=None):
            return (
                (expected_doc is None or doc_id == expected_doc)
                and (expected_clause is None or clause_no == expected_clause)
                and (expected_version is None or version is None or version == expected_version)
            )

        retrieval_hit = False
        citation_hit = False
        if expected_behavior == "refuse":
            refusal_total += 1
            passed = res["mode"] == "refusal"
            if passed:
                refusal_correct += 1
        else:
            answerable_total += 1
            retrieval_hit = any(pair_match(r["doc_id"], r["clause_no"], r.get("version")) for r in retrieved)
            citation_hit = any(pair_match(c["doc_id"], c["clause_no"], c.get("version")) for c in res["citations"])
            if retrieval_hit:
                answerable_retrieval += 1
            if citation_hit:
                answerable_citation += 1
            passed = citation_hit and res["mode"] != "refusal"
        if passed:
            e2e_pass += 1
        details.append(
            {
                "id": case.get("id", idx),
                "question": question,
                "expected_behavior": expected_behavior,
                "expected_doc_id": expected_doc,
                "expected_clause": expected_clause,
                "expected_version": expected_version,
                "actual_mode": res["mode"],
                "retrieval_hit": retrieval_hit if expected_behavior != "refuse" else None,
                "citation_hit": citation_hit if expected_behavior != "refuse" else None,
                "passed": passed,
                "top_score": res["top_score"],
                "latency_ms": res["latency_ms"],
                "citations": [
                    {
                        "doc_id": c["doc_id"],
                        "version": c.get("version"),
                        "clause_no": c["clause_no"],
                        "title": c["title"],
                    }
                    for c in res["citations"]
                ],
            }
        )

    total = len(cases)
    metrics = {
        "total": total,
        "retrieval_recall": round(answerable_retrieval / answerable_total, 4) if answerable_total else 0.0,
        "citation_accuracy": round(answerable_citation / answerable_total, 4) if answerable_total else 0.0,
        "refusal_accuracy": round(refusal_correct / refusal_total, 4) if refusal_total else 0.0,
        "e2e_accuracy": round(e2e_pass / total, 4) if total else 0.0,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "answerable_cases": answerable_total,
        "refusal_cases": refusal_total,
    }
    created_at = utc_now()
    run_id = None
    if save:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO eval_runs (created_at, total, metrics_json, details_json) VALUES (?,?,?,?)",
                (created_at, total, json.dumps(metrics, ensure_ascii=False), json.dumps(details, ensure_ascii=False)),
            )
            run_id = cur.lastrowid
    return {"run_id": run_id, "created_at": created_at, "metrics": metrics, "details": details}


def latest_eval() -> Optional[Dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM eval_runs ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    return {
        "run_id": row["id"],
        "created_at": row["created_at"],
        "total": row["total"],
        "metrics": json.loads(row["metrics_json"]),
        "details": json.loads(row["details_json"]),
    }
