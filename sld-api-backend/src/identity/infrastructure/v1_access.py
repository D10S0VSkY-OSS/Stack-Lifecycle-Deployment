# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v1's role predicates, answered by the workspace's Casbin policy.

v1 scopes data by squad itself, so its predicates ask "held anywhere in the workspace":
an admin of one squad is a superuser, as before. The v1 request session carries
its workspace (v1_scope) and the decider (attach); without either nothing is granted.
"""

import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.identity.domain.legacy_roles import V1_MASTER, holds_owner_role
from src.identity.domain.permissions import (
    READ_ONLY_ROLE,
    SUPERUSER_ROLE,
)
from src.identity.infrastructure.authz.access import AccessUnavailableError
from src.identity.infrastructure.authz.policy import WorkspacePolicy
from src.tenancy.infrastructure.legacy_rows import as_list, default_workspace_id
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.tenancy.infrastructure.v1_scope import NOWHERE, SCOPE

ACCESS = "sld.access"


def attach(db: Session, decider) -> None:
    db.info[ACCESS] = decider


def bound_workspace(db: Session | None) -> uuid.UUID | None:
    scope = db.info.get(SCOPE) if db is not None else None
    return scope if isinstance(scope, uuid.UUID) and scope != NOWHERE else None


def _policy(db: Session | None) -> WorkspacePolicy | None:
    workspace_id = bound_workspace(db)
    decider = db.info.get(ACCESS) if workspace_id else None
    if decider is None:
        return None
    try:
        return decider.policy(db, workspace_id)
    except AccessUnavailableError as error:
        raise HTTPException(
            status_code=503, detail="Authorization unavailable, try again."
        ) from error


def _is_master(db: Session, policy: WorkspacePolicy, user) -> bool:
    """V1_MASTER counts in default only, the one workspace v1's sync writes to."""
    if user.id in policy.owners:
        return True
    return V1_MASTER in policy.role_keys.get(user.id, ()) and in_default_workspace(db)


def is_owner(db: Session | None, user) -> bool:
    """A real owner: the only one who may touch the owner role, owners or the admin capability."""
    policy = _policy(db)
    return bool(policy and user.id in policy.owners)


def is_v1_master(db: Session | None, user) -> bool:
    """An owner, or a holder of a v1 custom role with the admin capability (V1_MASTER)."""
    policy = _policy(db)
    return bool(policy and _is_master(db, policy, user))


def is_superuser(db: Session | None, user) -> bool:
    """Masters and holders of the devops role (v1: owner, admin, admin-capability roles)."""
    policy = _policy(db)
    return bool(
        policy
        and (_is_master(db, policy, user) or SUPERUSER_ROLE in policy.role_keys.get(user.id, ()))
    )


def in_default_workspace(db: Session) -> bool:
    workspace_id = bound_workspace(db)
    return workspace_id is not None and workspace_id == default_workspace_id(db.connection())


def is_global_v1_master(db: Session | None, user) -> bool:
    return is_v1_master(db, user) and in_default_workspace(db)


def _is_an_owner(db: Session, target, custom) -> bool:
    policy = _policy(db)
    owners = policy.owners if policy else set()
    return target.id in owners or holds_owner_role(as_list(target.role), custom)


def _reaches_other_workspaces(db: Session, user, target) -> bool:
    """Accounts are global: editing one acts in every workspace it belongs to. Outside
    this one, only the account itself or an owner of each of those workspaces may."""
    if target is None or target.id == user.id:
        return False
    members = WorkspaceMemberRow
    theirs = {
        ws
        for (ws,) in db.query(members.workspace_id).filter(members.user_id == target.id)
        if ws != bound_workspace(db)
    }
    owned = {
        ws
        for (ws,) in db.query(members.workspace_id).filter(
            members.user_id == user.id, members.is_owner.is_(True)
        )
    }
    return bool(theirs - owned)


def require_account_reach(db: Session, user, target) -> None:
    """Before deleting an account or changing its password or email."""
    if _reaches_other_workspaces(db, user, target):
        raise HTTPException(status_code=403, detail="This user belongs to other workspaces")


def stored_roles(db: Session, roles) -> list[str]:
    """The exact keys a v1 write will store (rollout phase aware); 409 while unsafe."""
    from src.identity.infrastructure.role_rollout import RetiredKeyTaken, stored_role_keys

    try:
        return stored_role_keys(db.connection(), list(roles or []))
    except RetiredKeyTaken as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


def spans_all_squads(db: Session, stored) -> bool:
    """Squad `*` is for owner, auditor and finops, read from the exact stored keys."""
    from src.identity.infrastructure.legacy_access import vocabulary

    custom = vocabulary(db.connection()).custom
    wide = {READ_ONLY_ROLE, "finops"} - set(custom)
    return holds_owner_role(stored, custom) or bool(wide & set(stored))


def require_owner_for(db: Session, user, target, *role_lists) -> None:
    """owner and admin-capability roles make owners or v1 masters, and an owner's account
    is the workspace: only an owner hands those roles out, takes them away, or edits or
    deletes an owner (password, email included). target: the user acted on, or None.
    role_lists: the exact keys the write stores (stored_roles), never the raw input."""
    from src.identity.infrastructure.legacy_access import vocabulary

    vocab = vocabulary(db.connection())
    lists = (*role_lists, target.role if target else [])
    held = {r for roles in lists for r in as_list(roles)}
    touches = (
        holds_owner_role(held, vocab.custom)
        or bool(held & vocab.admin_keys)
        or (target is not None and _is_an_owner(db, target, vocab.custom))
    )
    if touches and not is_owner(db, user):
        raise HTTPException(status_code=403, detail="Only an owner can grant or remove that role")


def require_default_workspace(db: Session) -> None:
    """v1 user and role catalogue routes touch global rows: only from default."""
    if not in_default_workspace(db):
        raise HTTPException(status_code=403, detail="Not enough permissions")


def invalidate(db: Session, workspace_id: uuid.UUID | None = None) -> None:
    """After a committed change; defaults to the session's workspace."""
    workspace_id, decider = workspace_id or bound_workspace(db), db.info.get(ACCESS)
    if workspace_id and decider is not None:
        decider.invalidate(workspace_id)
