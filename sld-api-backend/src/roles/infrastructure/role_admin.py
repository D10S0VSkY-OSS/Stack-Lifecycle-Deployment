# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Role catalogue writes: masters define custom roles, in the default workspace only.
Built-in roles can be relabelled/re-scoped but not deleted."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.activity_logs.infrastructure import repositories as crud_activity
from src.identity.domain.legacy_roles import BUILTIN_ROLE_KEYS, PENDING, RETIRED_ROLE_KEYS
from src.identity.infrastructure import v1_access
from src.roles.domain.entities import roles as schemas
from src.roles.domain.entities.roles import CAPABILITIES
from src.roles.infrastructure import repositories as crud
from src.users.domain.users import User
from src.users.infrastructure import repositories as crud_users

# Built-in keys (seeded lazily) and retired ones (still read as aliases) stay free.
RESERVED_KEYS = BUILTIN_ROLE_KEYS | set(RETIRED_ROLE_KEYS) | {PENDING}


def _require_master(db: Session, current_user) -> None:
    if not crud_users.is_master(db, current_user):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    v1_access.require_default_workspace(db)


def _validate_caps(caps: list[str]) -> None:
    bad = [c for c in (caps or []) if c not in CAPABILITIES]
    if bad:
        raise HTTPException(status_code=400, detail=f"Unknown capabilities: {bad}")


async def create_role(
    role: schemas.RoleCreate,
    current_user: User,
    db: Session,
):
    _require_master(db, current_user)
    _validate_caps(role.capabilities)
    if role.key in RESERVED_KEYS or crud.get_role_by_key(db, role.key):
        raise HTTPException(status_code=409, detail="A role with this key already exists")
    result = crud.create_role(db=db, role=role)
    crud_activity.create_activity_log(
        db=db,
        username=current_user.username,
        squad=current_user.squad,
        action=f"Create role {role.key} ({', '.join(role.capabilities)})",
    )
    return result


async def update_role(
    role_id: int,
    role: schemas.RoleUpdate,
    current_user: User,
    db: Session,
):
    _require_master(db, current_user)
    if role.capabilities is not None:
        _validate_caps(role.capabilities)
    result = crud.update_role(db=db, role_id=role_id, role=role)
    if result is None:
        raise HTTPException(status_code=404, detail="Role not found")
    crud_activity.create_activity_log(
        db=db,
        username=current_user.username,
        squad=current_user.squad,
        action=f"Update role {result.key}",
    )
    return result


async def delete_role(
    role_id: int,
    current_user: User,
    db: Session,
):
    _require_master(db, current_user)
    row = crud.get_role_by_id(db, role_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Role not found")
    if row.builtin:
        raise HTTPException(status_code=400, detail="Built-in roles cannot be deleted")
    crud.delete_role_by_id(db, role_id)
    return {"result": "deleted", "role_id": role_id}
