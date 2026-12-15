# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/cloud-accounts and /cloud-providers of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status

from src.cloud_accounts.application import accounts as use_cases
from src.cloud_accounts.application.dto import (
    AccountCreate,
    AccountOut,
    AccountUpdate,
    BindingsPut,
    CheckOut,
    ProviderOut,
)
from src.cloud_accounts.application.ports import CheckQueue
from src.cloud_accounts.application.providers import provider_cards
from src.cloud_accounts.infrastructure.clouds import ReachableClouds
from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires, requires_somewhere
from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Cloud accounts"],
    responses=error_responses(401, 403, 404, 503),
)

AccountRef = Annotated[str, Path(max_length=64, description="cloud account id")]
Page = Annotated[PageQuery, Query()]
Reader = Annotated[WorkspaceContext, requires("cloud-accounts:read")]
# Lists and reads one by one: a member bound to some projects sees the accounts bound there.
ScopedReader = Annotated[WorkspaceContext, requires_somewhere("cloud-accounts:read")]
Writer = Annotated[WorkspaceContext, requires("cloud-accounts:write")]


def check_queue(request: Request) -> CheckQueue:
    return request.app.state.checks


def reachable_clouds(request: Request) -> ReachableClouds:
    return ReachableClouds(request.app.state.run_issuer)


Checks = Annotated[CheckQueue, Depends(check_queue)]
Clouds = Annotated[ReachableClouds, Depends(reachable_clouds)]


def _repo(db, context: WorkspaceContext) -> SqlCloudAccounts:
    return SqlCloudAccounts(db, context.workspace_id)


def _sees(context: WorkspaceContext) -> use_cases.Sees | None:
    """None for a workspace-wide reader; otherwise the bindings whose scope it reads."""
    if context.allows("cloud-accounts:read"):
        return None
    return lambda b: context.allows("cloud-accounts:read", b.project_id, b.environment_id)


def _scopes(db, context: WorkspaceContext) -> tuple[SqlProjects, SqlEnvironments]:
    return SqlProjects(db, context.workspace_id), SqlEnvironments(db, context.workspace_id)


@router.get(
    "/cloud-providers",
    operation_id="list_cloud_providers",
    summary="Clouds an account can connect, and how (onboarding cards)",
)
def list_cloud_providers(context: Reader, request: Request) -> list[ProviderOut]:
    issuer = request.app.state.run_issuer
    return provider_cards(context.workspace_id, issuer.issuer if issuer else None)


@router.get("/cloud-accounts", operation_id="list_cloud_accounts", summary="Cloud accounts")
def list_cloud_accounts(
    context: ScopedReader, db: DbSession, page: Page, checks: Checks
) -> PageOut[AccountOut]:
    return use_cases.list_accounts(_repo(db, context), page.request(), checks, _sees(context))


@router.post(
    "/cloud-accounts",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_cloud_account",
    summary="Connect a cloud account; its check starts at once",
    responses=error_responses(409, 422),
)
def create_cloud_account(
    data: AccountCreate,
    context: Writer,
    db: DbSession,
    clouds: Clouds,
    checks: Checks,
    request: Request,
    response: Response,
) -> AccountOut:
    scopes = _scopes(db, context)
    user_id = context.principal.user_id
    created = use_cases.create_account(_repo(db, context), scopes, clouds, checks, data, user_id)
    location = request.url_for("get_cloud_account", **request.path_params, account=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get(
    "/cloud-accounts/{account}", operation_id="get_cloud_account", summary="One cloud account"
)
def get_cloud_account(
    account: AccountRef, context: ScopedReader, db: DbSession, checks: Checks
) -> AccountOut:
    return use_cases.get_account(_repo(db, context), account, checks, _sees(context))


@router.patch(
    "/cloud-accounts/{account}",
    operation_id="update_cloud_account",
    summary="Rename, change settings or replace credentials",
    responses=error_responses(409, 422),
)
def update_cloud_account(
    account: AccountRef,
    data: AccountUpdate,
    context: Writer,
    db: DbSession,
    clouds: Clouds,
    checks: Checks,
) -> AccountOut:
    return use_cases.update_account(_repo(db, context), clouds, checks, account, data)


@router.delete(
    "/cloud-accounts/{account}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_cloud_account",
    summary="Delete an account no deployment uses",
    responses=error_responses(409),
)
def delete_cloud_account(account: AccountRef, context: Writer, db: DbSession) -> None:
    use_cases.delete_account(_repo(db, context), account)


@router.put(
    "/cloud-accounts/{account}/bindings",
    operation_id="put_cloud_account_bindings",
    summary="Replace the projects and environments the account serves",
    responses=error_responses(409, 422),
)
def put_cloud_account_bindings(
    account: AccountRef, data: BindingsPut, context: Writer, db: DbSession
) -> AccountOut:
    scopes = _scopes(db, context)
    return use_cases.put_bindings(_repo(db, context), scopes, account, data.bindings)


@router.post(
    "/cloud-accounts/{account}/checks",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="check_cloud_account",
    summary="Check again that the credentials open the cloud",
)
def check_cloud_account(
    account: AccountRef, context: Writer, db: DbSession, clouds: Clouds, checks: Checks
) -> CheckOut:
    return use_cases.request_check(_repo(db, context), clouds, checks, account)
