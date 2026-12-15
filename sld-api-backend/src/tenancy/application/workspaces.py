# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace use cases: resolve the request context, list, create, read and rename."""

import uuid
from collections.abc import Callable

from src.identity.domain.principal import Principal
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import ConflictError, ForbiddenError, NotFoundError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.dto import WorkspaceCreate, WorkspaceOut, WorkspaceUpdate
from src.tenancy.application.ports import Workspaces
from src.tenancy.application.project_term_dto import MyPreferencesIn, WorkspaceSettingsIn
from src.tenancy.domain.workspace import (
    ACTIVE,
    RESERVED_SLUGS,
    Access,
    WorkspaceContext,
    ensure_slug,
    slug_from,
)


def _hidden() -> NotFoundError:
    return NotFoundError("workspace not found")


AccessOf = Callable[[uuid.UUID, Principal], Access]


def resolve_context(
    workspaces: Workspaces, principal: Principal, ref: str, access_of: AccessOf
) -> WorkspaceContext:
    """Missing, suspended, not a member, or another workspace's API key: all 404."""
    row = workspaces.find(ref)
    if row is None or row.status != ACTIVE:
        raise _hidden()
    if principal.via_api_key and principal.api_key_workspace_id != row.id:
        raise _hidden()
    member = workspaces.members(row.id).of_user(principal.user_id)
    if member is None:
        raise _hidden()
    access = access_of(row.id, principal)
    return WorkspaceContext(row.id, row.slug, principal, member.is_owner, access)


def list_workspaces(
    workspaces: Workspaces,
    principal: Principal,
    request: PageRequest,
    browser: str | None = None,
) -> PageOut[WorkspaceOut]:
    """The caller's workspaces; an API key sees only its own (none if it has no workspace)."""
    if principal.via_api_key and principal.api_key_workspace_id is None:
        return PageOut[WorkspaceOut](items=[], next_cursor=None)
    rows = workspaces.of_member(principal.user_id, request, principal.api_key_workspace_id)
    page = Page.of(rows, request, key_of=lambda found: found[0].slug)
    items = [
        WorkspaceOut.of(row, is_owner, mine, principal.locale, browser)
        for row, is_owner, mine in page.items
    ]
    return PageOut[WorkspaceOut](items=items, next_cursor=page.next_cursor)


def create_workspace(
    workspaces: Workspaces,
    principal: Principal,
    data: WorkspaceCreate,
    browser: str | None = None,
) -> WorkspaceOut:
    """The creator becomes the owner. API keys act inside one workspace, never create one."""
    if principal.via_api_key:
        raise ForbiddenError("API keys cannot create workspaces", "API_KEY_NOT_ALLOWED")
    slug = ensure_slug(data.slug) if data.slug else slug_from(data.name)
    if slug in RESERVED_SLUGS or workspaces.slug_taken(slug):
        raise ConflictError(f"slug {slug} is taken", "SLUG_TAKEN")
    term = data.project_term.term() if data.project_term else None
    row = workspaces.create(slug, data.name, principal.user_id, term)
    return WorkspaceOut.of(row, True, None, principal.locale, browser)


def _seen(
    workspaces: Workspaces, context: WorkspaceContext, browser: str | None, row=None
) -> WorkspaceOut:
    """The workspace as the caller sees it, their own preferences included."""
    row = row or workspaces.find(str(context.workspace_id))
    member = workspaces.members(context.workspace_id).of_user(context.principal.user_id)
    my_view = member.cloud_view if member else None
    return WorkspaceOut.of(row, context.is_owner, my_view, context.principal.locale, browser)


def get_workspace(
    workspaces: Workspaces, context: WorkspaceContext, browser: str | None = None
) -> WorkspaceOut:
    return _seen(workspaces, context, browser)


def rename_workspace(
    workspaces: Workspaces,
    context: WorkspaceContext,
    data: WorkspaceUpdate,
    browser: str | None = None,
) -> WorkspaceOut:
    row = workspaces.rename(workspaces.find(str(context.workspace_id)), data.name)
    return _seen(workspaces, context, browser, row)


def update_settings(
    workspaces: Workspaces,
    context: WorkspaceContext,
    data: WorkspaceSettingsIn,
    browser: str | None = None,
) -> WorkspaceOut:
    """Each setting sent is replaced; the language also takes null (back to the browser's)."""
    row = workspaces.find(str(context.workspace_id))
    term = data.project_term.term() if data.project_term else None
    workspaces.save_settings(row, term, data.cloud_view)
    if "locale" in data.model_fields_set:
        workspaces.set_locale(row, data.locale)
    return _seen(workspaces, context, browser, row)


def update_my_preferences(
    workspaces: Workspaces,
    context: WorkspaceContext,
    data: MyPreferencesIn,
    browser: str | None = None,
) -> WorkspaceOut:
    members = workspaces.members(context.workspace_id)
    members.set_view(members.of_user(context.principal.user_id), data.cloud_view)
    return _seen(workspaces, context, browser)
