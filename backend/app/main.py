"""FastAPI entrypoint for the energy safety compliance knowledge base."""
import json
import time
from contextlib import asynccontextmanager
from typing import Dict, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import create_token, decode_token, verify_password
from .config import (
    APP_NAME,
    APP_VERSION,
    DATA_DIR,
    DEFAULT_ORGANIZATION,
    LLM_BASE_URL,
    LLM_MODEL,
    MAX_EVIDENCE_CLAUSES,
    REFUSAL_THRESHOLD,
    RETRIEVAL_TOP_K,
)
from .db import get_conn, get_user_by_id, get_user_by_username, init_db, rows_to_dicts
from .schemas import (
    AskRequest,
    AskResponse,
    ChangePasswordRequest,
    DocumentCreate,
    EvalRunRequest,
    FeedbackRequest,
    LoginRequest,
    SetupRequest,
    TokenResponse,
    UserCreate,
    UserUpdate,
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
from .services.parser import parse_bytes
from .services.rag import answer_question
from .services.users import (
    change_password,
    count_users,
    create_user,
    get_setting,
    list_users,
    record_login,
    setup_initial_admin,
    update_user,
)

# In-memory login throttling: >= 5 failed attempts locks the username for 5 minutes.
_LOGIN_FAILS: Dict[str, Dict] = {}
LOGIN_MAX_FAILS = 5
LOGIN_LOCK_SECONDS = 300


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


def _org_name() -> str:
    return get_setting("organization_name", DEFAULT_ORGANIZATION)


def get_current_user(authorization: Optional[str] = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或令牌缺失")
    payload = decode_token(authorization.split(" ", 1)[1].strip())
    if not payload:
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")
    user = get_user_by_username(payload.get("sub", ""))
    if not user or not user.get("is_active", 1):
        raise HTTPException(status_code=401, detail="账号不存在或已被停用")
    return {
        "id": user["id"],
        "sub": user["username"],
        "role": user["role"],
        "name": user.get("display_name") or user["username"],
    }


def require_admin(user=Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可执行此操作")
    return user


def require_editor(user=Depends(get_current_user)):
    if user.get("role") not in ("admin", "editor"):
        raise HTTPException(status_code=403, detail="仅管理员或编辑可维护知识库")
    return user


def _token_payload(user: Dict) -> Dict:
    token = create_token(user["username"], user["role"], user.get("display_name") or user["username"])
    return {
        "access_token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "display_name": user.get("display_name") or user["username"],
        },
    }


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": APP_VERSION}


@app.get("/api/auth/setup-status")
def setup_status():
    return {
        "needs_setup": count_users() == 0,
        "organization_name": _org_name(),
        "app_name": APP_NAME,
        "version": APP_VERSION,
    }


@app.post("/api/auth/setup", response_model=TokenResponse)
def auth_setup(payload: SetupRequest):
    try:
        user = setup_initial_admin(
            payload.username,
            payload.password,
            payload.display_name,
            payload.organization_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    record_login(user["username"])
    return _token_payload(user)


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    key = payload.username.lower()
    now = time.time()
    entry = _LOGIN_FAILS.get(key)
    if entry and entry.get("locked_until", 0) > now:
        wait_minutes = max(1, int((entry["locked_until"] - now) // 60) + 1)
        raise HTTPException(status_code=429, detail=f"登录失败次数过多，请约 {wait_minutes} 分钟后再试")
    user = get_user_by_username(payload.username)
    ok = bool(user and user.get("is_active", 1) and verify_password(payload.password, user["password_hash"]))
    if not ok:
        count = (entry or {}).get("count", 0) + 1
        locked_until = now + LOGIN_LOCK_SECONDS if count >= LOGIN_MAX_FAILS else 0
        _LOGIN_FAILS[key] = {"count": 0 if locked_until else count, "locked_until": locked_until}
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    _LOGIN_FAILS.pop(key, None)
    record_login(user["username"])
    return _token_payload(user)


@app.get("/api/me")
def me(user=Depends(get_current_user)):
    return {"id": user["id"], "username": user["sub"], "role": user["role"], "display_name": user["name"]}


@app.post("/api/auth/change-password")
def auth_change_password(payload: ChangePasswordRequest, user=Depends(get_current_user)):
    try:
        change_password(user["id"], payload.old_password, payload.new_password)
    except (ValueError, LookupError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "密码修改成功，请使用新密码重新登录"}


# ---------------- User & permission management (admin only) ----------------


@app.get("/api/users")
def users_list(user=Depends(require_admin)):
    return {"items": list_users()}


@app.post("/api/users")
def users_create(payload: UserCreate, user=Depends(require_admin)):
    try:
        created = create_user(payload.username, payload.password, payload.display_name, payload.role)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "用户创建成功", "user": created}


@app.patch("/api/users/{user_id}")
def users_update(user_id: int, payload: UserUpdate, user=Depends(require_admin)):
    fields = payload.model_dump(exclude_unset=True)
    try:
        updated = update_user(user_id, fields, acting_user_id=user["id"])
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "用户信息已更新", "user": updated}


# ---------------- Stats & settings ----------------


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
        "organization_name": _org_name(),
        "documents": docs,
        "clauses": clauses,
        "qa_count": qa_count,
        "user_count": count_users(),
        "mode_distribution": modes,
        "feedback_distribution": feedback,
        "latest_eval": ev["metrics"] if ev else None,
        "recent_logs": recent,
        "specialties": [r["specialty"] for r in specialties if r["specialty"]],
        "sites": sorted(site_set),
    }


@app.get("/api/settings/overview")
def settings_overview(user=Depends(get_current_user)):
    with get_conn() as conn:
        docs = conn.execute("SELECT COUNT(*) AS c FROM documents").fetchone()["c"]
        clauses = conn.execute("SELECT COUNT(*) AS c FROM clauses").fetchone()["c"]
    return {
        "organization_name": _org_name(),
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
        "storage": {
            "type": "SQLite",
            "data_dir": str(DATA_DIR),
            "documents": docs,
            "clauses": clauses,
            "users": count_users(),
        },
        "security": {
            "auth": "PBKDF2(120k) + HMAC signed token",
            "password_policy": "至少 8 位且包含字母和数字；连续 5 次登录失败锁定 5 分钟",
            "rbac": "admin（系统管理+知识库） / editor（知识库维护） / viewer（只读问答）",
            "audit": "qa_logs（trace_id / 模式 / 引用 / 耗时 / 反馈）",
        },
        "api_endpoints": [
            "GET /api/auth/setup-status",
            "POST /api/auth/setup",
            "POST /api/auth/login",
            "POST /api/auth/change-password",
            "GET/POST/PATCH /api/users",
            "GET /api/stats",
            "POST /api/qa/ask",
            "GET/POST/DELETE /api/documents (+ /upload)",
            "POST /api/eval/run",
            "GET /api/eval/latest",
        ],
    }


# ---------------- Knowledge base ----------------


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
def create_document(payload: DocumentCreate, user=Depends(require_editor)):
    try:
        result = ingest_document(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "文档已入库并重建条款索引", **result}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    doc_id: str = Form(...),
    title: str = Form(...),
    doc_type: str = Form("企业制度"),
    version: str = Form("1.0"),
    effective_date: str = Form(...),
    expiry_date: str = Form(""),
    status: str = Form("effective"),
    specialty: str = Form("综合"),
    sites: str = Form("通用"),
    source: str = Form("文件上传"),
    user=Depends(require_editor),
):
    if status not in ("effective", "draft", "abolished"):
        raise HTTPException(status_code=400, detail="状态不合法")
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件大小不能超过 20MB")
    try:
        _parsed_meta, body = parse_bytes(file.filename or "upload.txt", data, default_title=title)
        meta = {
            "doc_id": doc_id.strip(),
            "title": title.strip(),
            "doc_type": doc_type,
            "version": version,
            "effective_date": effective_date,
            "expiry_date": expiry_date or None,
            "status": status,
            "specialty": specialty,
            "sites": sites,
            "source": source or (file.filename or "文件上传"),
            "content": body,
        }
        result = ingest_document(meta)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"message": "文件解析成功并已入库", **result}


@app.delete("/api/documents/{doc_id}")
def remove_document(doc_id: str, version: Optional[str] = None, user=Depends(require_editor)):
    if not delete_document(doc_id, version=version):
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"message": "文档已删除"}


# ---------------- QA ----------------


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


# ---------------- Evaluation ----------------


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


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"detail": "服务内部错误，请查看后端日志"})
