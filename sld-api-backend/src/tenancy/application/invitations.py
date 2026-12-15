# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Invitations: offer a role (on the workspace, one project or one environment) to an
email; single use, expiring. Accepting grants exactly that scope, never a wider one.

The token is random, stored hashed, shown once. Accepting needs the invitee signed in
with the invited email; anything else looks like an unknown token.
"""

from collections.abc import Callable

from src.identity.application.members import scope_of
from src.identity.application.ports import Roles
from src.identity.application.role_dto import BindingCreate
from src.identity.application.roles import assignable_role
from src.identity.domain.access_rules import assert_can_grant
from src.identity.domain.principal import Principal
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError, NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.invitation_dto import (
    AcceptedOut,
    InvitationCreate,
    InvitationCreated,
    InvitationOut,
    InvitationPreview,
)
from src.tenancy.application.ports import InvitationInbox, Invitations, Places, Workspaces
from src.tenancy.domain.invitation import LIFETIME, TOKEN_PREFIX, new_token, token_hash
from src.tenancy.domain.workspace import ACTIVE, WorkspaceContext


def list_invitations(invitations: Invitations, request: PageRequest) -> PageOut[InvitationOut]:
    page = Page.of(invitations.page(request), request, key_of=lambda row: str(row.id))
    items = [InvitationOut.of(row) for row in page.items]
    return PageOut[InvitationOut](items=items, next_cursor=page.next_cursor)


def create_invitation(
    invitations: Invitations,
    roles: Roles,
    places: tuple[Places, Places],
    context: WorkspaceContext,
    data: InvitationCreate,
) -> InvitationCreated:
    """The inviter must be able to grant the role where the invitation puts it; the
    place is checked as a binding's: of this workspace, the environment of the project."""
    role = assignable_role(roles, data.role)
    wanted = BindingCreate(role=data.role, project_id=data.project, environment_id=data.environment)
    project_id, environment_id = scope_of(*places, wanted)

    def holds(permission: str) -> bool:
        return context.holds_over(permission, project_id, environment_id)

    assert_can_grant(set(role.permissions or []), holds)
    email = str(data.email).lower()
    if invitations.is_member(email):
        raise ConflictError("already a member", "ALREADY_MEMBER")
    invitations.drop_expired(email)
    token = new_token()
    row = invitations.create(
        email=email,
        role_id=role.id,
        project_id=project_id,
        environment_id=environment_id,
        token_hash=token_hash(token),
        expires_at=utc_now() + LIFETIME,
        invited_by=context.principal.user_id,
    )
    return InvitationCreated(invitation=InvitationOut.of(row), token=token)


def revoke_invitation(invitations: Invitations, ref: str) -> None:
    row = invitations.find(ref)
    if row is None:
        raise NotFoundError("invitation not found")
    if row.accepted_at is not None:
        raise ConflictError("the invitation was already accepted", "INVITATION_USED")
    invitations.delete(row)


def _usable(inbox: InvitationInbox, workspaces: Workspaces, principal: Principal, token: str):
    # An API key never joins anyone to anything: it gets the unknown-token answer.
    known = token.startswith(TOKEN_PREFIX) and not principal.via_api_key
    row = inbox.by_token(token) if known else None
    workspace = workspaces.find(str(row.workspace_id)) if row else None
    usable = (
        row is not None
        and row.accepted_at is None
        and workspace is not None
        and workspace.status == ACTIVE
        and row.email == (principal.email or "").lower()
    )
    if not usable:
        raise NotFoundError("invitation not found")
    if row.expires_at <= utc_now():
        raise ConflictError("the invitation expired", "INVITATION_EXPIRED")
    return row


def preview_invitation(
    inbox: InvitationInbox, workspaces: Workspaces, principal: Principal, token: str
) -> InvitationPreview:
    """Only the invited, signed-in user sees whose workspace it is; nothing changes."""
    row = _usable(inbox, workspaces, principal, token)
    inviter, role = inbox.preview_names(row)
    workspace = workspaces.find(str(row.workspace_id))
    return InvitationPreview(
        workspace_name=workspace.name,
        inviter=inviter,
        role=role,
        expires_at=row.expires_at.isoformat(),
    )


def accept_invitation(
    inbox: InvitationInbox,
    workspaces: Workspaces,
    principal: Principal,
    token: str,
    changed: Callable[[object], None],
) -> AcceptedOut:
    row = _usable(inbox, workspaces, principal, token)
    if not inbox.consume(row):
        raise NotFoundError("invitation not found")
    members = inbox.newcomers(row.workspace_id)
    member = members.of_user(principal.user_id) or members.join(principal.user_id)
    try:
        members.bind(member.id, row.role_id, row.project_id, row.environment_id)
    except ConflictError:  # already held there: accepting still consumes the token
        members.save()
    changed(row.workspace_id)
    workspace = workspaces.find(str(row.workspace_id))
    return AcceptedOut(workspace_id=str(workspace.id), workspace_slug=workspace.slug)
