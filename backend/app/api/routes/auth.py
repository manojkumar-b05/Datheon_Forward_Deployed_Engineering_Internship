import re
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from app.container import container
from app.core.config import get_settings
from app.core.passwords import DUMMY_HASH, hash_password, validate_password_strength, verify_password
from app.core.security import TIER_ROLES, Principal, get_principal
from app.core.tokens import create_token
from app.metadata.models import utc_now_iso

router = APIRouter(tags=["auth"])
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
_signups: dict[str, deque] = defaultdict(deque)


def public_user(u: dict) -> dict:
    return {"id": u["id"], "email": u["email"], "full_name": u["full_name"], "tier": u["tier"],
            "role": TIER_ROLES[u["tier"]], "is_active": bool(u["is_active"]),
            "created_at": u["created_at"], "last_login": u["last_login"]}


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL.match(v):
            raise ValueError("Enter a valid email address")
        return v


class SignupRequest(Credentials):
    full_name: str = Field(min_length=2, max_length=80)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        validate_password_strength(v)
        return v

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split())


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        validate_password_strength(v)
        return v


def _session(user: dict) -> dict:
    token, payload = create_token(user["id"])
    return {"access_token": token, "token_type": "bearer",
            "expires_in": get_settings().token_ttl_minutes * 60, "user": public_user(user)}


@router.post("/auth/signup", status_code=201, summary="Create an account (always starts at tier 1)")
def signup(body: SignupRequest, request: Request):
    s = get_settings()
    if not s.allow_signup:
        raise HTTPException(403, "Sign-ups are disabled. Ask an administrator for an account.")
    ip, now = (request.client.host if request.client else "unknown"), time.time()
    q = _signups[ip]
    while q and q[0] < now - 3600:
        q.popleft()
    if len(q) >= s.signup_rate_limit:
        raise HTTPException(429, "Too many sign-ups from this network. Try again later.")
    if container.db.users.get_by_email(body.email):
        raise HTTPException(409, "An account with this email already exists")
    q.append(now)
    user = {"id": uuid.uuid4().hex, "email": body.email, "full_name": body.full_name,
            "password_hash": hash_password(body.password), "tier": 1, "is_active": 1, "created_at": utc_now_iso()}
    container.db.users.create(user)
    return _session(container.db.users.get(user["id"]))


@router.post("/auth/login", summary="Sign in with email and password")
def login(body: Credentials):
    s, users = get_settings(), container.db.users
    user = users.get_by_email(body.email)
    now = datetime.now(timezone.utc)
    if user and user["locked_until"] and datetime.fromisoformat(user["locked_until"]) > now:
        mins = int((datetime.fromisoformat(user["locked_until"]) - now).total_seconds() // 60) + 1
        raise HTTPException(429, f"Too many failed attempts. Try again in {mins} minute(s).")
    ok = verify_password(body.password, user["password_hash"] if user else DUMMY_HASH)
    if not user or not ok or not user["is_active"]:
        if user and not ok:
            fails = user["failed_attempts"] + 1
            fields = {"failed_attempts": fails}
            if fails >= s.login_max_attempts:
                fields = {"failed_attempts": 0, "locked_until": (now + timedelta(minutes=s.lockout_minutes)).isoformat()}
            users.update(user["id"], **fields)
        raise HTTPException(401, "Invalid email or password")
    users.update(user["id"], failed_attempts=0, locked_until=None, last_login=utc_now_iso())
    return _session(users.get(user["id"]))


@router.get("/auth/me", summary="Current user and clearance")
def me(p: Principal = Depends(get_principal)):
    if p.kind == "user":
        return public_user(container.db.users.get(p.user_id))
    return {"id": None, "email": None, "full_name": f"API key ({TIER_ROLES[p.tier]})", "tier": p.tier,
            "role": TIER_ROLES[p.tier], "is_active": True, "created_at": None, "last_login": None}


@router.post("/auth/logout", status_code=204, summary="Revoke the current token")
def logout(p: Principal = Depends(get_principal)):
    if p.jti and p.exp:
        container.db.users.revoke(p.jti, p.exp)
        container.db.users.purge_expired_revocations(int(time.time()))


@router.post("/auth/change-password", status_code=204)
def change_password(body: PasswordChange, p: Principal = Depends(get_principal)):
    if p.kind != "user":
        raise HTTPException(400, "API keys have no password")
    user = container.db.users.get(p.user_id)
    if not verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(400, "Current password is incorrect")
    container.db.users.update(p.user_id, password_hash=hash_password(body.new_password))
