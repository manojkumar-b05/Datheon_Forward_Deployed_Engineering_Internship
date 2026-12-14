"""Minimal HS256-signed bearer tokens (JWT-style) using only the standard library."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from functools import lru_cache

from app.core.config import get_settings


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


@lru_cache
def _secret() -> bytes:
    s = get_settings()
    if s.secret_key:
        return s.secret_key.encode()
    path = s.data_dir / "secret.key"
    s.data_dir.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip().encode()


def create_token(user_id: str) -> tuple[str, dict]:
    payload = {"sub": user_id, "exp": int(time.time()) + get_settings().token_ttl_minutes * 60, "jti": secrets.token_hex(8)}
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}", payload


def decode_token(token: str) -> dict:
    """Raises ValueError for any malformed, forged or expired token."""
    try:
        body, sig = token.split(".")
        expected = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            raise ValueError("bad signature")
        payload = json.loads(_unb64(body))
        if payload["exp"] < time.time():
            raise ValueError("expired")
        return payload
    except Exception as exc:
        raise ValueError("invalid token") from exc
