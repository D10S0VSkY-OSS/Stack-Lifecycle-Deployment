# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/me and /workspaces of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from src.composition.v1_workspace import house_newcomer
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application import me
from src.tenancy.application import workspaces as use_cases
from src.tenancy.application.dto import (
    MeOut,
    MyLocaleIn,
    MyPermissionsOut,
    WorkspaceCreate,
    WorkspaceOut,
    WorkspaceUpdate,
)
from src.tenancy.application.project_term_dto import MyPreferencesIn, WorkspaceSettingsIn
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import (
    BrowserLocale,
    CurrentWorkspace,
    Workspaces,
    requires,
)
from src.users.infrastructure.preferences import locale_saver

router = APIRouter(responses=error_responses(401, 503))


@router.get("/me", tags=["Me"], operation_id="get_me", summary="The calling user")
def get_me(principal: CurrentPrincipal, browser: BrowserLocale) -> MeOut:
    return me.get_me(principal, browser)


@router.put(
    "/me/preferences",
    tags=["Me"],
    operation_id="update_my_preferences",
    summary="The caller's own UI language, in every workspace (null = the defaults)",
    responses=error_responses(403, 422),
)
def update_my_preferences(
    data: MyLocaleIn, principal: CurrentPrincipal, db: DbSession, browser: BrowserLocale
) -> MeOut:
    return me.update_my_locale(locale_saver(db), principal, data, browser)


@router.get(
    "/workspaces",
    tags=["Workspaces"],
    operation_id="list_workspaces",
    summary="Workspaces the caller belongs to",
)
def list_workspaces(
    principal: CurrentPrincipal,
    repo: Workspaces,
    db: DbSession,
    page: Annotated[PageQuery, Query()],
    browser: BrowserLocale,
) -> PageOut[WorkspaceOut]:
    if not principal.via_api_key:
        house_newcomer(db, principal.user_id)
    return use_cases.list_workspaces(repo, principal, page.request(), browser)


@router.post(
    "/workspaces",
    status_code=status.HTTP_201_CREATED,
    tags=["Workspaces"],
    operation_id="create_workspace",
    summary="Create a workspace; the caller becomes its owner",
    responses=error_responses(403, 409, 422),
)
def create_workspace(
    data: WorkspaceCreate,
    principal: CurrentPrincipal,
    repo: Workspaces,
    request: Request,
    response: Response,
    browser: BrowserLocale,
) -> WorkspaceOut:
    created = use_cases.create_workspace(repo, principal, data, browser)
    response.headers["Location"] = str(request.url_for("get_workspace", ws=created.id))
    return created


@router.get(
    "/workspaces/{ws}",
    tags=["Workspaces"],
    operation_id="get_workspace",
    summary="One workspace",
    responses=error_responses(404),
)
def get_workspace(
    context: CurrentWorkspace, repo: Workspaces, browser: BrowserLocale
) -> WorkspaceOut:
    return use_cases.get_workspace(repo, context, browser)


@router.patch(
    "/workspaces/{ws}",
    tags=["Workspaces"],
    operation_id="update_workspace",
    summary="Rename a workspace",
    responses=error_responses(403, 404, 422),
)
def update_workspace(
    data: WorkspaceUpdate,
    repo: Workspaces,
    context: Annotated[WorkspaceContext, requires("workspace:manage")],
    browser: BrowserLocale,
) -> WorkspaceOut:
    return use_cases.rename_workspace(repo, context, data, browser)


@router.patch(
    "/workspaces/{ws}/settings",
    tags=["Workspaces"],
    operation_id="update_workspace_settings",
    summary="Change workspace settings: the project term, the default view and language",
    responses=error_responses(403, 404, 422),
)
def update_workspace_settings(
    data: WorkspaceSettingsIn,
    repo: Workspaces,
    context: Annotated[WorkspaceContext, requires("workspace:manage")],
    browser: BrowserLocale,
) -> WorkspaceOut:
    return use_cases.update_settings(repo, context, data, browser)


@router.put(
    "/workspaces/{ws}/me/preferences",
    tags=["Workspaces"],
    operation_id="update_my_workspace_preferences",
    summary="The caller's own view in this workspace (null = the workspace's default)",
    responses=error_responses(404, 422),
)
def update_my_workspace_preferences(
    data: MyPreferencesIn, repo: Workspaces, context: CurrentWorkspace, browser: BrowserLocale
) -> WorkspaceOut:
    return use_cases.update_my_preferences(repo, context, data, browser)


@router.get(
    "/workspaces/{ws}/me/permissions",
    tags=["Workspaces"],
    operation_id="get_my_workspace_permissions",
    summary="What the caller may do in this workspace (for the UI; every route still checks)",
    responses=error_responses(404),
)
def get_my_workspace_permissions(context: CurrentWorkspace) -> MyPermissionsOut:
    return me.my_permissions(context)
