# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Account writes of /api/v2/platform, run through the v1 bodies so every v1 rule holds:
only an owner touches owners and admin roles, accounts in other workspaces stay out of
reach, `*` squads only for wide roles, the password policy, the role rollout lock, the
Casbin resync and the activity lines. v2 adds 404, 409 and 422 where v1 said 400."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.platform_admin.infrastructure.http.gate import PlatformCaller
from src.shared_kernel.domain.errors import ConflictError, NotFoundError, ValidationFailedError
from src.users.domain.users import UserCreate, UserUpdate
from src.users.infrastructure import account_admin
from src.users.infrastructure.models import ApiKey, User

UNIQUE = ("username", "fullname", "email")
UNCHANGED_PASSWORD = ""  # v1 keeps the stored password for an empty one


@contextmanager
def v1_rules() -> Iterator[None]:
    """v1 answers 400 for what v2 calls a validation failure."""
    try:
        yield
    except HTTPException as error:
        if error.status_code != 400:
            raise
        raise ValidationFailedError(str(error.detail), "INVALID_REQUEST") from error


def find(db: Session, user_id: str) -> User:
    row = db.get(User, int(user_id)) if user_id.isdigit() else None
    if row is None:
        raise NotFoundError("user not found")
    return row


def find_pending(db: Session, user_id: str) -> User:
    row = find(db, user_id)
    if "pending" not in (row.role or []):
        raise NotFoundError("pending user not found")
    return row


def require_free(db: Session, values: dict, own_id: int | None = None) -> None:
    """username, full name and email are unique: 409 instead of a database error."""
    for field in UNIQUE:
        if values.get(field) is None:
            continue
        taken = db.query(User.id).filter(getattr(User, field) == values[field]).first()
        if taken is not None and taken.id != own_id:
            raise ConflictError(f"{field} already in use", f"{field.upper()}_TAKEN")


async def create(caller: PlatformCaller, values: dict) -> User:
    require_free(caller.db, values)
    body = UserCreate(**values)
    with v1_rules():
        created = await account_admin.create_user(body, caller.user, caller.db)
    return find(caller.db, str(created.id))


def _as_stored(target: User, changes: dict) -> UserUpdate:
    """The whole account, as the v1 form sent it, with the changes on top."""
    current = {
        "username": target.username,
        "fullname": target.fullname,
        "email": target.email,
        "is_active": bool(target.is_active),
        "squad": list(target.squad or []),
        "role": list(target.role or []),
        "password": UNCHANGED_PASSWORD,
    }
    return UserUpdate.model_construct(**(current | changes))  # stored values: as they are


async def update(caller: PlatformCaller, target: User, changes: dict) -> User:
    if changes.get("is_active") is False and target.id == caller.user.id:
        raise ConflictError("you cannot deactivate yourself", "CANNOT_DEACTIVATE_SELF")
    require_free(caller.db, changes, target.id)
    with v1_rules():
        await account_admin.update_user(
            str(target.id), _as_stored(target, changes), caller.user, caller.db
        )
    caller.db.refresh(target)
    return target


async def deactivate(caller: PlatformCaller, target: User) -> User:
    return await update(caller, target, {"is_active": False})


async def approve(caller: PlatformCaller, target: User, role: list, squad: list) -> User:
    if "pending" in role:
        raise ValidationFailedError("approve with a real role", "INVALID_REQUEST")
    return await update(caller, target, {"role": role, "squad": squad})


async def reject(caller: PlatformCaller, target: User) -> None:
    with v1_rules():
        await account_admin.delete_user_by_id_or_username(
            user=str(target.id), current_user=caller.user, db=caller.db
        )


async def delete(caller: PlatformCaller, target: User) -> None:
    """Only a deactivated account, never your own; its API keys go with it."""
    if target.id == caller.user.id:
        raise ConflictError("you cannot delete yourself", "CANNOT_DELETE_SELF")
    if target.is_active:
        raise ConflictError("deactivate the user first", "USER_ACTIVE")
    user_id = target.id
    await reject(caller, target)  # v1 owner and reach rules, then the row goes
    caller.db.query(ApiKey).filter(ApiKey.user_id == user_id).delete()
    caller.db.commit()
