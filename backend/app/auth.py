"""Password hashing and stateless HMAC-signed token helpers (stdlib only)."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time

from .config import AUTH_SECRET, TOKEN_TTL_SECONDS

PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations))
        return hmac.compare_digest(dk.hex(), digest)
    except Exception:
        return False


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def validate_password_strength(password: str) -> None:
    """Enterprise password policy: at least 8 chars, letters + digits."""
    if not password or len(password) < 8:
        raise ValueError("密码长度至少 8 位")
    if len(password) > 128:
        raise ValueError("密码长度不能超过 128 位")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("密码需同时包含字母和数字")


def validate_username(username: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username or ""):
        raise ValueError("用户名需为 3-32 位字母、数字、下划线、点或短横线")


def create_token(subject: str, role: str, display_name: str = "") -> str:
    payload = {
        "sub": subject,
        "role": role,
        "name": display_name or subject,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    body = _b64encode(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    signature = _b64encode(hmac.new(AUTH_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{signature}"


def decode_token(token: str):
    try:
        body, signature = token.split(".", 1)
        expected = _b64encode(hmac.new(AUTH_SECRET.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature):
            return None
        payload = json.loads(_b64decode(body).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None
