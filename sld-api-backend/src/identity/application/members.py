# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Member use cases: owner flag, removal and role bindings, under the escalation rules."""

from collections.abc import Callable

from src.identity.application.ports import Members, Roles
from src.identity.application.role_dto import BindingCreate, BindingOut, MemberOut, MemberUpdate
from src.identity.application.roles import assignable_role, found_role
from src.identity.domain.access_rules import (
    assert_can_grant,
    assert_keeps_an_owner,
    assert_owner_grant,
)
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.ports import Places
from src.tenancy.domain.workspace import WorkspaceContext

Changed = Callable[[], None]


def _out(members: Members, pairs) -> list[MemberOut]:
    bindings = members.bindings([member.id for member, _ in pairs])
    return [
        MemberOut.of(member, user, [BindingOut.of(b, key) for b, key in bindings[member.id]])
        for member, user in pairs
    ]


def _found(members: Members, member_id: str):
    pair = members.find(member_id)
    if pair is None:
        raise NotFoundError("member not found")
    return pair


def list_members(members: Members, request: PageRequest) -> PageOut[MemberOut]:
    page = Page.of(members.page(request), request, key_of=lambda pair: str(pair[0].id))
    return PageOut[MemberOut](items=_out(members, page.items), next_cursor=page.next_cursor)


def get_member(members: Members, member_id: str) -> MemberOut:
    return _out(members, [_found(members, member_id)])[0]


def set_owner(
    members: Members,
    context: WorkspaceContext,
    member_id: str,
    data: MemberUpdate,
    changed: Changed,
) -> MemberOut:
    """Only owners make or unmake owners, and a workspace keeps one."""
    member, user = _found(members, member_id)
    assert_owner_grant(context.is_owner)
    if member.is_owner and not data.is_owner:
        assert_keeps_an_owner(members.owners(), leaving_is_owner=True)
    member.is_owner = data.is_owner
    members.save()
    changed()
    return get_member(members, member_id)


def remove_member(
    members: Members,
    roles: Roles,
    context: WorkspaceContext,
    member_id: str,
    changed: Changed,
) -> None:
    """Removing a member takes the power to unbind every role it holds."""
    member, _ = _found(members, member_id)
    for binding, _key in members.bindings([member.id])[member.id]:
        _assert_may_unbind(roles, context, binding)
    if member.is_owner:
        assert_owner_grant(context.is_owner)
        assert_keeps_an_owner(members.owners(), leaving_is_owner=True)
    members.delete(member)
    changed()


def scope_of(db_projects: Places, db_envs: Places, data: BindingCreate):
    """The binding's project and environment, both of this workspace, or 404."""
    project = db_projects.find(data.project_id) if data.project_id else None
    environment = db_envs.find(data.environment_id) if data.environment_id else None
    if (data.project_id and project is None) or (data.environment_id and environment is None):
        raise NotFoundError("project or environment not found")
    foreign = (
        environment
        and environment.project_id
        and (project is None or environment.project_id != project.id)
    )
    if foreign:
        raise ValidationFailedError("that environment belongs to another project", "SCOPE")
    return (project.id if project else None), (environment.id if environment else None)


def bind(
    members: Members,
    roles: Roles,
    places: tuple[Places, Places],
    context: WorkspaceContext,
    member_id: str,
    data: BindingCreate,
    changed: Changed,
) -> MemberOut:
    """Nobody grants, at a scope, a permission they do not hold over that whole scope."""
    member, _ = _found(members, member_id)
    role = assignable_role(roles, data.role)
    project_id, environment_id = scope_of(*places, data)

    def holds(permission: str) -> bool:
        return context.holds_over(permission, project_id, environment_id)

    assert_can_grant(set(role.permissions or []), holds)
    members.bind(member.id, role.id, project_id, environment_id)
    changed()
    return get_member(members, member_id)


def _assert_may_unbind(roles: Roles, context: WorkspaceContext, binding) -> None:
    role = found_role(roles, str(binding.role_id))

    def holds(permission: str) -> bool:
        return context.holds_over(permission, binding.project_id, binding.environment_id)

    assert_can_grant(set(role.permissions or []), holds)


def unbind(
    members: Members,
    roles: Roles,
    context: WorkspaceContext,
    member_id: str,
    binding_id: str,
    changed: Changed,
) -> None:
    """Removing a binding takes the same power as granting it."""
    member, _ = _found(members, member_id)
    binding = members.binding(member.id, binding_id)
    if binding is None:
        raise NotFoundError("binding not found")
    _assert_may_unbind(roles, context, binding)
    members.delete(binding)
    changed()
