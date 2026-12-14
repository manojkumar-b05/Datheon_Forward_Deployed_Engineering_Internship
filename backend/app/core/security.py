"""Backend-enforced access control.

A caller's clearance comes ONLY from a verified bearer token (user account) or an API key.
Any tier supplied in a request body or query can lower the ceiling but never raise it.
"""
import hmac
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException

from app.core.config import get_settings

TIER_NAMES = {1: "public", 2: "internal", 3: "confidential", 4: "restricted"}
TIER_ROLES = {1: "viewer", 2: "analyst", 3: "manager", 4: "admin"}


@dataclass
class Principal:
    tier: int
    kind: str  # "user" | "api_key"
    user_id: str | None = None
    email: str | None = None
    full_name: str | None = None
    jti: str | None = None
    exp: int | None = None


def get_principal(authorization: str | None = Header(default=None),
                  x_api_key: str | None = Header(default=None)) -> Principal:
    from app.container import container
    from app.core.tokens import decode_token

    if authorization and authorization.lower().startswith("bearer "):
        try:
            payload = decode_token(authorization[7:].strip())
        except ValueError:
            raise HTTPException(401, "Session expired or invalid. Sign in again.")
        users = container.db.users
        user = users.get(payload["sub"])
        if not user or not user["is_active"] or users.is_revoked(payload["jti"]):
            raise HTTPException(401, "Session expired or invalid. Sign in again.")
        return Principal(user["tier"], "user", user["id"], user["email"], user["full_name"], payload["jti"], payload["exp"])
    if x_api_key:
        for key, tier in get_settings().api_keys.items():
            if hmac.compare_digest(key, x_api_key):
                return Principal(tier, "api_key")
        raise HTTPException(401, "Invalid API key")
    raise HTTPException(401, "Authentication required")


def get_clearance(principal: Principal = Depends(get_principal)) -> int:
    return principal.tier


def require_clearance(minimum: int):
    def dependency(clearance: int = Depends(get_clearance)) -> int:
        if clearance < minimum:
            raise HTTPException(403, f"Requires clearance tier {minimum} ({TIER_NAMES[minimum]}) or higher")
        return clearance

    return dependency


def resolve_max_tier(clearance: int, requested: int | None) -> int:
    """Effective tier ceiling for a query: never above the caller's clearance."""
    return clearance if requested is None else max(1, min(requested, clearance))
