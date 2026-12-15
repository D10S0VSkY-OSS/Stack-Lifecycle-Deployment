# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/governance of /api/v2: Custodian policy templates, policies, runs."""

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.deploy.infrastructure.placement import resolve_project
from src.policies.application import governance as use_cases
from src.policies.application.dto import (
    GovernancePolicyCreate,
    GovernancePolicyOut,
    GovernancePolicyUpdate,
    PolicyRunOut,
    PolicyRunQueued,
    TemplateQuery,
)
from src.policies.application.run import run_policy_now
from src.policies.application.templates import template_catalog
from src.policies.infrastructure.account_binding import check_bound
from src.policies.infrastructure.custodian_runner import CustodianRunner
from src.policies.infrastructure.sql_governance import SqlGovernancePolicies, SqlPolicyRuns
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}/governance",
    tags=["Governance"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("governance:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("governance:write")]
Runner = Annotated[WorkspaceContext, requires_somewhere("governance:run")]
# Named apart from {policy_id} (OPA policies): every path parameter names one resource.
PolicyRef = Annotated[str, Path(max_length=20, description="governance policy id")]
Page = Annotated[PageQuery, Query()]


def _account_of(db, context: WorkspaceContext):
    return lambda provider, account_id, project_id: check_bound(
        db, context.workspace_id, provider, account_id, project_id
    )


def _repo(db, context: WorkspaceContext, permission: str) -> SqlGovernancePolicies:
    bind_workspace(db, context.workspace_id)  # the run helper reads through v1 repositories
    return SqlGovernancePolicies(db, context.workspace_id, context.visible_projects(permission))


@router.get(
    "/templates", operation_id="list_governance_templates", summary="Built-in policy templates"
)
def list_governance_templates(
    context: Reader, query: Annotated[TemplateQuery, Query()]
) -> list[dict[str, Any]]:
    return template_catalog(section=query.section)


@router.get("/policies", operation_id="list_governance_policies", summary="Policies you can see")
def list_governance_policies(
    context: Reader, db: DbSession, page: Page
) -> PageOut[GovernancePolicyOut]:
    return use_cases.list_policies(_repo(db, context, "governance:read"), page.request())


@router.post(
    "/policies",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_governance_policy",
    summary="Create a policy from a template in a project",
)
def create_governance_policy(
    data: GovernancePolicyCreate,
    context: Writer,
    db: DbSession,
    request: Request,
    response: Response,
) -> GovernancePolicyOut:
    repo = _repo(db, context, "governance:write")
    place = resolve_project(db, context.workspace_id, data.project)
    created = use_cases.create_policy(repo, context, place, _account_of(db, context), data)
    location = request.url_for(
        "get_governance_policy", **request.path_params, governance_policy_id=created.id
    )
    response.headers["Location"] = str(location)
    return created


@router.get(
    "/policies/{governance_policy_id}",
    operation_id="get_governance_policy",
    summary="One policy and its last run",
)
def get_governance_policy(
    governance_policy_id: PolicyRef, context: Reader, db: DbSession
) -> GovernancePolicyOut:
    return use_cases.get_policy(_repo(db, context, "governance:read"), governance_policy_id)


@router.patch(
    "/policies/{governance_policy_id}",
    operation_id="update_governance_policy",
    summary="Change a policy; switching to enforce needs the template's permission",
)
def update_governance_policy(
    governance_policy_id: PolicyRef, data: GovernancePolicyUpdate, context: Writer, db: DbSession
) -> GovernancePolicyOut:
    repo = _repo(db, context, "governance:write")
    return use_cases.update_policy(repo, context, governance_policy_id, data)


@router.delete(
    "/policies/{governance_policy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_governance_policy",
    summary="Delete a policy",
)
def delete_governance_policy(
    governance_policy_id: PolicyRef, context: Writer, db: DbSession
) -> Response:
    use_cases.delete_policy(_repo(db, context, "governance:write"), context, governance_policy_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/policies/{governance_policy_id}/runs",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="run_governance_policy",
    summary="Run a policy now in its saved mode",
)
def run_governance_policy(
    governance_policy_id: PolicyRef, context: Runner, db: DbSession
) -> PolicyRunQueued:
    repo = _repo(db, context, "governance:run")
    row = use_cases.runnable(repo, context, governance_policy_id, _account_of(db, context))
    run_id = run_policy_now(CustodianRunner(db), row.id, context.principal.username)
    return PolicyRunQueued(run_id=str(run_id), mode=row.mode)


@router.get(
    "/policies/{governance_policy_id}/runs",
    operation_id="list_governance_policy_runs",
    summary="Runs of a policy, newest first",
)
def list_governance_policy_runs(
    governance_policy_id: PolicyRef, context: Reader, db: DbSession, page: Page
) -> PageOut[PolicyRunOut]:
    repo = _repo(db, context, "governance:read")
    runs = SqlPolicyRuns(db, context.workspace_id)
    return use_cases.list_runs(repo, runs, governance_policy_id, page.request())
