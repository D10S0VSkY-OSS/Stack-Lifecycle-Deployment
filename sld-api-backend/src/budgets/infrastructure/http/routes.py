# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/budgets and /finops-summary of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.activity_logs.infrastructure.recorder import record
from src.budgets.application import budgets as use_cases
from src.budgets.application.dto import BudgetCreate, BudgetOut, BudgetUpdate, FinopsOut
from src.budgets.infrastructure.sql_budgets import SqlBudgets
from src.deploy.infrastructure.placement import resolve_project
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.application.guards import found
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Budgets"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("budgets:read")]
Writer = Annotated[WorkspaceContext, requires_somewhere("budgets:write")]
BudgetRef = Annotated[str, Path(max_length=20, description="budget id")]


def _repo(db, context: WorkspaceContext, permission: str) -> SqlBudgets:
    return SqlBudgets(db, context.workspace_id, context.visible_projects(permission))


@router.get("/budgets", operation_id="list_budgets", summary="Budgets you can see")
def list_budgets(
    context: Reader, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[BudgetOut]:
    return use_cases.list_budgets(_repo(db, context, "budgets:read"), page.request())


@router.post(
    "/budgets",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_budget",
    summary="Set a project's monthly budget",
    responses=error_responses(409),
)
def create_budget(
    data: BudgetCreate, context: Writer, db: DbSession, request: Request, response: Response
) -> BudgetOut:
    place = resolve_project(db, context.workspace_id, data.project)
    created = use_cases.create_budget(_repo(db, context, "budgets:write"), context, place, data)
    record(
        db,
        context,
        [created.project],
        f"Set budget {data.amount} {data.currency} for {created.project}",
    )
    location = request.url_for("get_budget", **request.path_params, budget_id=created.id)
    response.headers["Location"] = str(location)
    return created


@router.get("/budgets/{budget_id}", operation_id="get_budget", summary="One budget")
def get_budget(budget_id: BudgetRef, context: Reader, db: DbSession) -> BudgetOut:
    return BudgetOut.of(found(_repo(db, context, "budgets:read"), budget_id, "budget"))


@router.patch("/budgets/{budget_id}", operation_id="update_budget", summary="Change a budget")
def update_budget(
    budget_id: BudgetRef, data: BudgetUpdate, context: Writer, db: DbSession
) -> BudgetOut:
    changed = use_cases.update_budget(_repo(db, context, "budgets:write"), context, budget_id, data)
    record(db, context, [changed.project], f"Update budget for {changed.project}")
    return changed


@router.delete(
    "/budgets/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_budget",
    summary="Delete a budget",
)
def delete_budget(budget_id: BudgetRef, context: Writer, db: DbSession) -> Response:
    use_cases.delete_budget(_repo(db, context, "budgets:write"), context, budget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/finops-summary",
    operation_id="get_finops_summary",
    summary="Budget against estimated monthly spend, per project you can see",
)
def get_finops_summary(context: Reader, db: DbSession) -> FinopsOut:
    return use_cases.finops_summary(_repo(db, context, "budgets:read"))
