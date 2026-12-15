# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Role use cases: the catalogue, and custom roles under the escalation rules."""

from collections.abc import Callable

from src.identity.application.ports import Roles
from src.identity.application.role_dto import PermissionsOut, RoleCreate, RoleOut, RoleUpdate
from src.identity.domain.access_rules import (
    assert_can_grant,
    assert_mutable,
    assert_permissions_valid,
)
from src.identity.domain.legacy_roles import V1_MASTER
from src.identity.domain.permissions import CATALOGUE
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import ConflictError, NotFoundError, ValidationFailedError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.domain.workspace import WorkspaceContext

Changed = Callable[[], None]  # drops the workspace's cached policy, here and elsewhere


def found_role(roles: Roles, ref: str):
    row = roles.find(ref)
    if row is None:
        raise NotFoundError("role not found")
    return row


def assignable_role(roles: Roles, ref: str):
    """A role v2 may hand out: V1_MASTER only ever comes from v1's own sync in default."""
    row = found_role(roles, ref)
    if row.key == V1_MASTER:
        raise ValidationFailedError("that role is managed by v1 only", "ROLE_NOT_ASSIGNABLE")
    return row


def _grantable(context: WorkspaceContext, permissions) -> list[str]:
    """Valid, and held workspace-wide by the actor: a role applies everywhere it is bound."""
    wanted = assert_permissions_valid(permissions)
    assert_can_grant(wanted, context.holds_over)
    return wanted


def permission_catalogue() -> PermissionsOut:
    return PermissionsOut(items=sorted(CATALOGUE))


def list_roles(roles: Roles, request: PageRequest) -> PageOut[RoleOut]:
    page = Page.of(roles.page(request), request, key_of=lambda row: row.key)
    return PageOut[RoleOut](items=[RoleOut.of(r) for r in page.items], next_cursor=page.next_cursor)


def create_role(roles: Roles, context: WorkspaceContext, data: RoleCreate) -> RoleOut:
    permissions = _grantable(context, data.permissions)
    if roles.find(data.key):
        raise ConflictError(f"role {data.key} exists", "ROLE_KEY_TAKEN")
    row = roles.create(
        key=data.key,
        name=data.name,
        description=data.description,
        permissions=permissions,
        is_system=False,
    )
    return RoleOut.of(row)


def update_role(
    roles: Roles, context: WorkspaceContext, ref: str, data: RoleUpdate, changed: Changed
) -> RoleOut:
    row = found_role(roles, ref)
    assert_mutable(row.is_system)
    changes = data.model_dump(exclude_unset=True)
    if "permissions" in changes:
        changes["permissions"] = _grantable(context, changes["permissions"] or [])
        # Nor may anyone strip from a role permissions they could not grant back.
        assert_can_grant(set(row.permissions or []), context.holds_over)
    updated = roles.update(row, changes)
    changed()
    return RoleOut.of(updated)


def delete_role(roles: Roles, context: WorkspaceContext, ref: str) -> None:
    row = found_role(roles, ref)
    assert_mutable(row.is_system)
    assert_can_grant(set(row.permissions or []), context.holds_over)
    if roles.in_use(row.id):
        raise ConflictError("the role is bound, invited or capping a key", "ROLE_IN_USE")
    roles.delete(row)
