# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""WorkspaceContext from /workspaces/{ws}/... and permissions declared in route signatures."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Header, Path, Request

from src.identity.infrastructure.authz.access import AccessDecider
from src.identity.infrastructure.authz.member_access import MemberAccess
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.shared_kernel.domain.errors import ForbiddenError
from src.shared_kernel.domain.locale import browser_locale
from src.shared_kernel.infrastructure.http import DbSession
from src.tenancy.application.workspaces import resolve_context
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.rls import scope_rows
from src.tenancy.infrastructure.sql_workspaces import SqlWorkspaces

WorkspaceRef = Annotated[str, Path(max_length=64, description="workspace id or slug")]


def workspaces(db: DbSession) -> SqlWorkspaces:
    return SqlWorkspaces(db)


Workspaces = Annotated[SqlWorkspaces, Depends(workspaces)]


def access_decider(request: Request) -> AccessDecider:
    return request.app.state.access


Decider = Annotated[AccessDecider, Depends(access_decider)]


def workspace_context(
    ws: WorkspaceRef, principal: CurrentPrincipal, repo: Workspaces, decider: Decider, db: DbSession
) -> WorkspaceContext:
    def access_of(workspace_id, caller) -> MemberAccess:
        policy = decider.policy(db, workspace_id)
        return MemberAccess(policy, caller.user_id, caller.api_key_role_id)

    context = resolve_context(repo, principal, ws, access_of)
    scope_rows(db, context.workspace_id)  # RLS: this request's rows only
    return context


CurrentWorkspace = Annotated[WorkspaceContext, Depends(workspace_context)]


def _browser(
    accept_language: Annotated[str | None, Header(description="the browser's languages")] = None,
) -> str | None:
    return browser_locale(accept_language)


# The browser's language (or the one picked at sign-in, which the web sends instead).
BrowserLocale = Annotated[str | None, Depends(_browser)]


def requires_somewhere(permission: str):
    """For lists filtered per item: the caller holds permission in at least one scope."""

    def check(context: CurrentWorkspace) -> WorkspaceContext:
        if not context.allows_somewhere(permission):
            raise ForbiddenError(f"missing permission {permission}", "PERMISSION_DENIED")
        return context

    check.__name__ = "requires_somewhere_" + permission.replace(":", "_").replace("-", "_")
    return Depends(check)


def access_changed(context: CurrentWorkspace, decider: Decider):
    """Call after a committed change to roles, members or keys of the workspace."""
    return lambda: decider.invalidate(context.workspace_id)


AccessChanged = Annotated[Callable[[], None], Depends(access_changed)]


def requires(permission: str):
    """Route dependency: the caller must hold permission in the path's workspace.

    Not a member answers 404 (from the context); a member without it answers 403.
    """

    def check(context: CurrentWorkspace) -> WorkspaceContext:
        if not context.allows(permission):
            raise ForbiddenError(f"missing permission {permission}", "PERMISSION_DENIED")
        return context

    check.__name__ = "requires_" + permission.replace(":", "_").replace("-", "_")
    return Depends(check)
