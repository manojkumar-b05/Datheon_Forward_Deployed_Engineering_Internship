from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.api.routes.auth import public_user
from app.container import container
from app.core.passwords import hash_password, validate_password_strength
from app.core.security import Principal, get_principal, require_clearance

router = APIRouter(tags=["users"])


class UserPatch(BaseModel):
    tier: int | None = Field(default=None, ge=1, le=4)
    is_active: bool | None = None


class PasswordReset(BaseModel):
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strength(cls, v: str) -> str:
        validate_password_strength(v)
        return v


def _target(user_id: str) -> dict:
    u = container.db.users.get(user_id)
    if not u:
        raise HTTPException(404, "User not found")
    return u


@router.get("/users", summary="List all accounts (admin)")
def list_users(_: int = Depends(require_clearance(4))):
    return [public_user(u) for u in container.db.users.list_all()]


@router.patch("/users/{user_id}", summary="Change a user's tier or active state (admin)")
def patch_user(user_id: str, body: UserPatch, _: int = Depends(require_clearance(4)),
               me: Principal = Depends(get_principal)):
    _target(user_id)
    if user_id == me.user_id:
        raise HTTPException(400, "You can't change your own tier or active state")
    fields = {}
    if body.tier is not None:
        fields["tier"] = body.tier
    if body.is_active is not None:
        fields["is_active"] = int(body.is_active)
    if fields:
        container.db.users.update(user_id, **fields)
    return public_user(container.db.users.get(user_id))


@router.post("/users/{user_id}/reset-password", status_code=204, summary="Set a new password (admin)")
def reset_password(user_id: str, body: PasswordReset, _: int = Depends(require_clearance(4))):
    _target(user_id)
    container.db.users.update(user_id, password_hash=hash_password(body.new_password), failed_attempts=0, locked_until=None)
