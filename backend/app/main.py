"""FastAPI entrypoint for the energy safety compliance knowledge base."""
import json
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import create_token, decode_token, verify_password
from .config import (
    APP_NAME,
    APP_VERSION,
    DATA_DIR,
    LLM_BASE_URL,
    LLM_MODEL,
    MAX_EVIDENCE_CLAUSES,
    REFUSAL_THRESHOLD,
    RETRIEVAL_TOP_K,
)
from .db import get_conn, get_user_by_username, init_db, rows_to_dicts, utc_now
from .schemas import (
    AskRequest,
    AskResponse,
    DocumentCreate,
    EvalRunRequest,
    FeedbackRequest,
    LoginRequest,
    TokenResponse,
)
from .services.evaluator import latest_eval, run_evaluation
from .services.knowledge import (
    count_documents,
    delete_document,
    get_document,
    ingest_directory,
    ingest_document,
    list_documents,
)
from .services.rag import answer_question


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if count_documents() == 0:
        ingest_directory()
    yield


app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或令牌缺失")
    payload = decode_token(authorization.split(" ", 1)[1].strip())
    if not payload:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    return payload


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    user = get_user_by_username(payload.username)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_token(user["username"], user["role"], user.get("display_name") or user["username"])
    return {
        "access_token": token,
        "user": {
            "username": user["username"],
            "role": user["role"],
            "display_name": user.get("display_name") or user["username"],
        },
    }


@app.get("/api/me")
def me(user=Depends(get_current_user)):
    return {"username": user["sub"], "role": user["role"], "display_name": user.get("name")}


@app.get("/api/stats")
def stats(user=Depends(get_current_user)):
    with get_conn() as conn:
        docs = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        clauses = conn.execute("SELECT COUNT(*) AS c FROM clauses").fetchone()["c"]
        qa_count = conn.execute("SELECT COUNT(*) AS c FROM qa_logs").fetchone()["c"]
        modes = rows_to_dicts(conn.execute("SELECT mode, COUNT(*) AS count FROM qa_logs GROUP BY mode").fetchall())
        feedback = rows_to_dicts(
            conn.execute(
                "SELECT feedback, COUNT(*) AS count FROM qa_logs WHERE feedback IS NOT NULL GROUP BY feedback"
            ).fetchall()
        )
        recent = rows_to_dicts(
            conn.execute("SELECT * FROM qa_logs ORDER BY id DESC LIMIT 8").fetchall()
        )
        specialties = rows_to_dicts(
            conn.execute("SELECT DISTINCT specialty FROM documents ORDER BY specialty").fetchall()
        )
        sites_raw = conn.execute("SELECT sites FROM documents").fetchall()
    site_set = set()
    for row in sites_raw:
        for s in (row["sites"] or "").split(","):
            s = s.strip()
            if s and s not in ("通用", "全部"):
                site_set.add(s)
    for item in recent:
        try:
            item["citations"] = json.loads(item.pop("citations_json") or "[]")
        except Exception:
            item["citations"] = []
    ev = latest_eval()
    return {
        "documents": docs,
        "clauses": clauses,
        "qa_count": qa_count,
        "mode_distribution": modes,
        "feedback_distribution": feedback,
        "latest_eval": ev["metrics"] if ev else None,
        "recent_logs": recent,
        "specialties": [r["specialty"] for r in specialties if r["specialty"]],
        "sites": sorted(site_set),
    }


@app.get("/api/documents")
def documents(keyword: str = "", specialty: str = "", status: str = "", user=Depends(get_current_user)):
    return {"items": list_documents(keyword=keyword, specialty=specialty, status=status)}


@app.get("/api/documents/{doc_id}")
def document_detail(doc_id: str, version: Optional[str] = None, user=Depends(get_current_user)):
    doc = get_document(doc_id, version=version)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@app.post("/api/documents")
def create_document(payload: DocumentCreate, user=Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可维护知识库")
    try:
        result = ingest_document(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "文档已入库并重建条款索引", **result}


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: str, version: Optional[str] = None, user=Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可维护知识库")
    if not delete_document(doc_id, version=version):
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"message": "文档已删除"}


@app.post("/api/qa/ask", response_model=AskResponse)
def qa_ask(payload: AskRequest, user=Depends(get_current_user)):
    result = answer_question(
        question=payload.question,
        site=payload.site,
        specialty=payload.specialty,
        as_of=payload.as_of,
        username=user["sub"],
        log=True,
    )
    result.pop("_retrieved", None)
    return result


@app.post("/api/qa/{trace_id}/feedback")
def qa_feedback(trace_id: str, payload: FeedbackRequest, user=Depends(get_current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM qa_logs WHERE trace_id = ?", (trace_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="问答记录不存在")
        conn.execute(
            "UPDATE qa_logs SET feedback = ?, comment = ? WHERE trace_id = ?",
            (payload.rating, payload.comment, trace_id),
        )
    return {"message": "反馈已记录"}


@app.get("/api/qa/logs")
def qa_logs(limit: int = 20, user=Depends(get_current_user)):
    limit = max(1, min(limit, 100))
    with get_conn() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM qa_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall())
    for item in rows:
        try:
            item["citations"] = json.loads(item.pop("citations_json") or "[]")
        except Exception:
            item["citations"] = []
    return {"items": rows}


@app.get("/api/eval/golden")
def eval_golden(user=Depends(get_current_user)):
    from .config import GOLDEN_PATH

    if not GOLDEN_PATH.exists():
        return {"items": []}
    items = []
    for line in GOLDEN_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            items.append(json.loads(line))
    return {"items": items}


@app.get("/api/eval/latest")
def eval_latest(user=Depends(get_current_user)):
    return latest_eval() or {"message": "尚未运行评测"}


@app.post("/api/eval/run")
def eval_run(payload: EvalRunRequest, user=Depends(get_current_user)):
    return run_evaluation(as_of=payload.as_of)


@app.get("/api/settings/overview")
def settings_overview(user=Depends(get_current_user)):
    with get_conn() as conn:
        docs = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        clauses = conn.execute("SELECT COUNT(*) AS c FROM clauses").fetchone()["c"]
    return {
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "llm": {
            "configured": bool(LLM_BASE_URL and LLM_MODEL),
            "base_url": LLM_BASE_URL or "",
            "model": LLM_MODEL or "",
            "fallback": "extractive",
        },
        "retrieval": {
            "strategy": "hybrid: BM25 + TF-IDF + char n-gram",
            "top_k": RETRIEVAL_TOP_K,
            "refusal_threshold": REFUSAL_THRESHOLD,
            "max_evidence_clauses": MAX_EVIDENCE_CLAUSES,
        },
        "storage": {"type": "SQLite", "data_dir": str(DATA_DIR), "documents": docs, "clauses": clauses},
        "security": {"auth": "PBKDF2 + HMAC signed token", "rbac": "admin / viewer", "audit": "qa_logs"},
        "api_endpoints": [
            "POST /api/auth/login",
            "GET /api/stats",
            "POST /api/qa/ask",
            "GET /api/documents",
            "POST /api/documents",
            "POST /api/eval/run",
            "GET /api/eval/latest",
        ],
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": "服务内部错误，请查看后端日志"})
