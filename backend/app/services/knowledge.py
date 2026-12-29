"""Knowledge base operations: documents, clauses, version filtering."""
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from ..config import POLICY_DIR
from ..db import get_conn, utc_now
from .chunker import chunk_clauses
from .parser import parse_file


def _sites_to_str(sites) -> str:
    if isinstance(sites, (list, tuple)):
        return ",".join(str(s).strip() for s in sites if str(s).strip())
    return str(sites or "").strip()


def ingest_document(meta: Dict, body: Optional[str] = None) -> Dict:
    """Create or replace one version of a document and its clause chunks."""
    doc_id = str(meta.get("doc_id") or "").strip()
    title = str(meta.get("title") or "").strip()
    if not doc_id or not title:
        raise ValueError("doc_id and title are required")
    content = body if body is not None else str(meta.get("content") or "")
    if not content.strip():
        raise ValueError("document content is empty")

    clauses = chunk_clauses(content)
    now = utc_now()
    version = str(meta.get("version") or "1.0")
    effective_date = str(meta.get("effective_date") or date.today().isoformat())
    expiry_date = meta.get("expiry_date") or None
    if expiry_date in ("", "null", "None"):
        expiry_date = None
    status = str(meta.get("status") or "effective")
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM documents WHERE doc_id = ? AND version = ?", (doc_id, version)
        ).fetchone()
        if existing:
            doc_pk = existing["id"]
            conn.execute(
                """UPDATE documents SET title=?, doc_type=?, effective_date=?, expiry_date=?,
                   status=?, specialty=?, sites=?, source=?, content=?, updated_at=? WHERE id=?""",
                (
                    title,
                    str(meta.get("doc_type") or "企业制度"),
                    effective_date,
                    expiry_date,
                    status,
                    str(meta.get("specialty") or "综合"),
                    _sites_to_str(meta.get("sites")),
                    str(meta.get("source") or "手动录入"),
                    content,
                    now,
                    doc_pk,
                ),
            )
            conn.execute("DELETE FROM clauses WHERE document_id = ?", (doc_pk,))
        else:
            cur = conn.execute(
                """INSERT INTO documents (doc_id, title, doc_type, version, effective_date, expiry_date,
                   status, specialty, sites, source, content, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    doc_id,
                    title,
                    str(meta.get("doc_type") or "企业制度"),
                    version,
                    effective_date,
                    expiry_date,
                    status,
                    str(meta.get("specialty") or "综合"),
                    _sites_to_str(meta.get("sites")),
                    str(meta.get("source") or "手动录入"),
                    content,
                    now,
                    now,
                ),
            )
            doc_pk = cur.lastrowid
        for idx, clause in enumerate(clauses):
            conn.execute(
                "INSERT INTO clauses (document_id, clause_no, heading, content, order_index) VALUES (?,?,?,?,?)",
                (doc_pk, clause["clause_no"], clause.get("heading", ""), clause["content"], idx),
            )
    return {"doc_id": doc_id, "version": version, "id": doc_pk, "title": title, "clauses": len(clauses)}


def ingest_directory(directory: Path = POLICY_DIR) -> List[Dict]:
    results = []
    if not directory.exists():
        return results
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in {".md", ".markdown", ".txt", ".pdf", ".docx"}:
            continue
        try:
            meta, body = parse_file(path)
            if not meta.get("doc_id"):
                meta["doc_id"] = path.stem
            if not meta.get("title"):
                meta["title"] = path.stem
            meta.setdefault("source", path.name)
            results.append(ingest_document(meta, body))
        except Exception as exc:  # keep ingesting other files
            results.append({"file": path.name, "error": str(exc)})
    return results


def count_documents() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]


def list_documents(keyword: str = "", specialty: str = "", status: str = "") -> List[Dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT d.*, (SELECT COUNT(*) FROM clauses c WHERE c.document_id = d.id) AS clause_count
               FROM documents d ORDER BY d.doc_id, d.effective_date DESC, d.id DESC"""
        ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        if keyword:
            kw = keyword.lower()
            hay = f"{item['doc_id']} {item['title']} {item['specialty']} {item['sites']}".lower()
            if kw not in hay:
                continue
        if specialty and item["specialty"] != specialty:
            continue
        if status and item["status"] != status:
            continue
        items.append(item)
    return items


def get_document(doc_id: str, version: Optional[str] = None) -> Optional[Dict]:
    with get_conn() as conn:
        if version:
            row = conn.execute(
                "SELECT * FROM documents WHERE doc_id = ? AND version = ?", (doc_id, version)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM documents WHERE doc_id = ? ORDER BY effective_date DESC, id DESC LIMIT 1",
                (doc_id,),
            ).fetchone()
        if not row:
            return None
        doc = dict(row)
        clauses = conn.execute(
            "SELECT clause_no, heading, content, order_index FROM clauses WHERE document_id = ? ORDER BY order_index",
            (row["id"],),
        ).fetchall()
        doc["clauses"] = [dict(c) for c in clauses]
        return doc


def delete_document(doc_id: str, version: Optional[str] = None) -> bool:
    with get_conn() as conn:
        if version:
            row = conn.execute(
                "SELECT id FROM documents WHERE doc_id = ? AND version = ?", (doc_id, version)
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM documents WHERE id = ?", (row["id"],))
        else:
            row = conn.execute("SELECT id FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
        return True


def get_clauses(site: Optional[str] = None, specialty: Optional[str] = None, as_of: Optional[str] = None) -> List[Dict]:
    """Return clauses valid at as_of, optionally filtered by site/specialty."""
    cutoff = as_of or date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT c.clause_no, c.heading, c.content, c.order_index,
                      d.doc_id, d.title, d.doc_type, d.version, d.effective_date, d.expiry_date,
                      d.status, d.specialty, d.sites, d.source
               FROM clauses c JOIN documents d ON d.id = c.document_id
               ORDER BY d.id, c.order_index"""
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        if item["status"] == "draft":
            continue
        if item["effective_date"] and item["effective_date"] > cutoff:
            continue
        if item["expiry_date"] and item["expiry_date"] < cutoff:
            continue
        if site:
            sites = [s.strip() for s in (item["sites"] or "").split(",") if s.strip()]
            if sites and site not in sites and "通用" not in sites and "全部" not in sites:
                continue
        if specialty:
            if item["specialty"] != specialty and item["specialty"] != "通用":
                continue
        result.append(item)
    return result
