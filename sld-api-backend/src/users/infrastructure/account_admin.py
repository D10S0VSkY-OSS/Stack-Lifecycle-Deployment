# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Accounts: who may create, change or remove a user, and which roles and squads they may
hand out. Users are global rows, so only the default workspace's administrators do."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.activity_logs.infrastructure import repositories as crud_activity
from src.identity.domain.legacy_roles import canonical_roles
from src.identity.infrastructure import v1_access
from src.roles.infrastructure import repositories as crud_roles
from src.shared.helpers.get_data import (
    activity_log,
    check_role_user,
    check_squad_user,
    user_squad_scope,
)
from src.shared.security import deps
from src.users.domain.users import SUPPORTED_ROLES, User, UserCreate, UserUpdate
from src.users.infrastructure import repositories as crud_users

# Account fields shared by every workspace the user belongs to (role and squad are not).
GLOBAL_FIELDS = ("username", "email", "fullname", "is_active")


def _check_grant(db: Session, current_user: User, role: list, squad: list, stored: list) -> None:
    """Whether current_user may give these roles (stored: as they will be kept) and squads."""
    # Check role: built-in roles plus any admin-defined custom role (roles table).
    valid_roles = set(SUPPORTED_ROLES) | {r.key for r in crud_roles.get_all_roles(db)}
    if not all(item in valid_roles for item in canonical_roles(role)):
        raise HTTPException(
            status_code=403,
            detail=f"Unknown role. Allowed: {sorted(valid_roles)}",
        )
    # Squad "*" (ALL squads) is reserved for cross-squad roles: Owner,
    # the read-only Cybersecurity/auditor, and FinOps (cost oversight).
    if "*" in squad and not v1_access.spans_all_squads(db, stored):
        raise HTTPException(
            status_code=403,
            detail="ALL (*) squad is only allowed for Owner, Auditor or FinOps roles",
        )
    # Get squad from current user
    if not crud_users.is_master(db, current_user):
        if not check_squad_user(current_user.squad, squad):
            raise HTTPException(
                status_code=403,
                detail=f"Not enough permissions for some of these squads {squad}",
            )
        if not check_role_user(db, current_user.role, stored):
            raise HTTPException(
                status_code=403,
                detail=f"Not enough permissions for some of these roles {role}",
            )


async def create_user(
    user: UserCreate,
    current_user: User,
    db: Session,
):
    """
    Create user and define squad and privilege
    """

    # Check if the user has privileges
    if not crud_users.is_superuser(db, current_user):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    v1_access.require_default_workspace(db)
    stored = v1_access.stored_roles(db, user.role)  # what the checks must see
    v1_access.require_owner_for(db, current_user, None, stored)
    _check_grant(db, current_user, user.role, user.squad, stored)
    user.role = stored
    # Check if user exists
    db_user = crud_users.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(status_code=400, detail="Username already registered")
    deps.validate_password(user.username, user.password)
    try:
        result = crud_users.create_user(db=db, user=user)
        crud_activity.create_activity_log(
            db=db,
            username=current_user.username,
            squad=user.squad,
            action=f"Create User {user.username}",
        )
        return result
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


def _changes_account(user: UserUpdate, target, unset: list) -> bool:
    sent = (f for f in GLOBAL_FIELDS if getattr(user, f) not in unset)
    changed = any(getattr(user, f) != getattr(target, f, None) for f in sent)
    return user.password not in unset or changed


async def update_user(
    user_id: str,
    user: UserUpdate,
    current_user: User,
    db: Session,
):
    """
    Update user
    """
    # Check if the user has privileges
    if not crud_users.is_superuser(db, current_user):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    v1_access.require_default_workspace(db)
    target = crud_users.get_user_by_id(db, id=user_id)
    stored = v1_access.stored_roles(db, user.role)  # what the checks must see
    v1_access.require_owner_for(db, current_user, target, stored)
    check_None = [None, "", "string"]
    if _changes_account(user, target, check_None):
        v1_access.require_account_reach(db, current_user, target)
    _check_grant(db, current_user, user.role, user.squad, stored)
    user.role = stored
    if user.password not in check_None:
        deps.validate_password(user.username, user.password)
    try:
        # Push task data
        result = crud_users.update_user(db=db, user_id=user_id, user=user)
        crud_activity.create_activity_log(
            db=db,
            username=current_user.username,
            squad=user.squad,
            action=f"Update user {result.username}",
        )
        return result
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


@activity_log
async def delete_user_by_id_or_username(
    user,
    current_user: User,
    db: Session,
):
    v1_access.require_default_workspace(db)  # users are global rows
    target = (
        crud_users.get_user_by_id(db, id=user)
        if user.isdigit()
        else crud_users.get_user_by_username(db, username=user)
    )
    v1_access.require_owner_for(db, current_user, target)
    v1_access.require_account_reach(db, current_user, target)
    if crud_users.is_master(db, current_user):
        if not user.isdigit():
            return crud_users.delete_user_by_name(db=db, username=user)
        return crud_users.delete_user_by_id(db=db, id=user)
    if not crud_users.is_superuser(db, current_user):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    if not user_squad_scope(db, user, current_user.squad):
        raise HTTPException(status_code=403, detail="Not enough permissions")
    try:
        if not user.isdigit():
            return crud_users.delete_user_by_name(db=db, username=user)
        result = crud_users.delete_user_by_id(db=db, id=user)
        return result
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))
