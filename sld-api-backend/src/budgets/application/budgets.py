# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/budgets (v2): one monthly budget per project.

Reads and writes are asked at the budget's project; the repository is already narrowed
to the projects the caller reaches, so another project's budget is a 404.
"""

from src.budgets.application.dto import (
    BudgetCreate,
    BudgetOut,
    BudgetUpdate,
    FinopsOut,
    FinopsRowOut,
    FinopsTotalsOut,
)
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.guards import found, require


def list_budgets(repo, request: PageRequest) -> PageOut[BudgetOut]:
    rows = repo.newest_first(request.cursor, request.limit)
    page = Page.of(rows, request, key_of=lambda r: str(r.id))
    return PageOut[BudgetOut](
        items=[BudgetOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def create_budget(repo, context, place, data: BudgetCreate) -> BudgetOut:
    """place: (project id, squad) of data.project."""
    project_id, squad = place
    require(context, "budgets:write", project_id)
    if repo.of_project(project_id) is not None:
        raise ConflictError("this project has a budget", "BUDGET_EXISTS")
    row = repo.create(
        squad=squad,
        project_id=project_id,
        amount=data.amount,
        currency=data.currency,
        notes=data.notes,
        created_at=utc_now(),
    )
    return BudgetOut.of(row)


def update_budget(repo, context, budget_id: str, data: BudgetUpdate) -> BudgetOut:
    row = found(repo, budget_id, "budget")
    require(context, "budgets:write", row.project_id)
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(row, field, value)
    row.updated_at = utc_now()
    repo.save()
    return BudgetOut.of(row)


def delete_budget(repo, context, budget_id: str) -> None:
    row = found(repo, budget_id, "budget")
    require(context, "budgets:write", row.project_id)
    repo.delete(row)


def _row(project_id, squad: str) -> dict:
    return {
        "project_id": str(project_id) if project_id else None,
        "project": squad or "",
        "amount": 0.0,
        "currency": "USD",
        "deployments": 0,
        "spend": 0.0,
    }


def finops_summary(repo) -> FinopsOut:
    """Budget against estimated spend per project; projects with either one appear."""
    rows: dict = {}
    for budget in repo.every():
        rows[budget.project_id] = _row(budget.project_id, budget.squad) | {
            "amount": float(budget.amount or 0),
            "currency": budget.currency or "USD",
        }
    for spent in repo.spend():
        row = rows.setdefault(spent["project_id"], _row(spent["project_id"], spent["squad"]))
        row |= {"deployments": spent["deployments"], "spend": spent["spend"]}
    out = [
        FinopsRowOut(**r, over_budget=bool(r["amount"]) and r["spend"] > r["amount"])
        for r in sorted(rows.values(), key=lambda r: r["project"])
    ]
    totals = FinopsTotalsOut(
        budget=sum(r.amount for r in out),
        deployments=sum(r.deployments for r in out),
        spend=sum(r.spend for r in out),
        projects=len(out),
    )
    return FinopsOut(rows=out, totals=totals)
