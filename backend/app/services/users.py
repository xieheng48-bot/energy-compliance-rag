"""Enterprise user management and organization settings."""
from typing import Dict, List, Optional

from ..auth import hash_password, validate_password_strength, validate_username, verify_password
from ..db import get_conn, get_user_by_id, get_user_by_username, utc_now

VALID_ROLES = {"admin", "editor", "viewer"}


def _public(row: Dict) -> Dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row.get("display_name") or row["username"],
        "role": row["role"],
        "is_active": bool(row.get("is_active", 1)),
        "last_login_at": row.get("last_login_at"),
        "created_at": row["created_at"],
    }


def count_users() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]


def list_users() -> List[Dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    return [_public(dict(r)) for r in rows]


def get_setting(key: str, default: str = "") -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def setup_initial_admin(username: str, password: str, display_name: str = "", organization_name: str = "") -> Dict:
    if count_users() > 0:
        raise ValueError("系统已完成初始化，请直接登录")
    validate_username(username)
    validate_password_strength(password)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, display_name, is_active, created_at) VALUES (?,?,?,?,?,?)",
            (
                username,
                hash_password(password),
                "admin",
                display_name.strip() or "系统管理员",
                1,
                utc_now(),
            ),
        )
        user_id = cur.lastrowid
    if organization_name.strip():
        set_setting("organization_name", organization_name.strip())
    return _public(get_user_by_id(user_id))


def create_user(username: str, password: str, display_name: str = "", role: str = "viewer") -> Dict:
    validate_username(username)
    validate_password_strength(password)
    if role not in VALID_ROLES:
        raise ValueError("角色不合法")
    if get_user_by_username(username):
        raise ValueError("用户名已存在")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, display_name, is_active, created_at) VALUES (?,?,?,?,?,?)",
            (username, hash_password(password), role, display_name.strip() or username, 1, utc_now()),
        )
        user_id = cur.lastrowid
    return _public(get_user_by_id(user_id))


def update_user(user_id: int, fields: Dict, acting_user_id: Optional[int] = None) -> Dict:
    user = get_user_by_id(user_id)
    if not user:
        raise LookupError("用户不存在")
    new_role = fields.get("role", user["role"])
    new_active = fields.get("is_active", bool(user.get("is_active", 1)))
    if acting_user_id == user_id:
        if not new_active:
            raise ValueError("不能停用当前登录账号")
        if new_role != "admin":
            raise ValueError("不能降级当前登录账号")
    if new_role not in VALID_ROLES:
        raise ValueError("角色不合法")
    display_name = fields.get("display_name", user.get("display_name") or user["username"])
    password_hash = user["password_hash"]
    if fields.get("new_password"):
        validate_password_strength(fields["new_password"])
        password_hash = hash_password(fields["new_password"])
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET display_name=?, role=?, is_active=?, password_hash=? WHERE id=?",
            (display_name.strip() if isinstance(display_name, str) else display_name, new_role, 1 if new_active else 0, password_hash, user_id),
        )
    return _public(get_user_by_id(user_id))


def change_password(user_id: int, old_password: str, new_password: str) -> None:
    user = get_user_by_id(user_id)
    if not user:
        raise LookupError("用户不存在")
    if not verify_password(old_password, user["password_hash"]):
        raise ValueError("原密码不正确")
    validate_password_strength(new_password)
    with get_conn() as conn:
        conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(new_password), user_id))


def record_login(username: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE users SET last_login_at=? WHERE username=?", (utc_now(), username))
