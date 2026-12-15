# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/budgets and finops-summary (v2)."""

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
Currency = Field(default="USD", min_length=1, max_length=8)


class BudgetCreate(BaseModel):
    model_config = _STRICT
    project: str = Field(max_length=64, description="project id or slug; one budget each")
    amount: float = Field(default=0.0, ge=0, description="monthly limit")
    currency: str = Currency
    notes: str | None = Field(default=None, max_length=300)


class BudgetUpdate(BaseModel):
    model_config = _STRICT
    amount: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=1, max_length=8)
    notes: str | None = Field(default=None, max_length=300)


class BudgetOut(BaseModel):
    id: str
    project_id: str | None
    project: str = Field(description="the project's v1 squad name")
    amount: float
    currency: str
    notes: str | None
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row) -> BudgetOut:
        return cls(
            id=str(row.id),
            project_id=str(row.project_id) if row.project_id else None,
            project=row.squad,
            amount=float(row.amount or 0),
            currency=row.currency or "USD",
            notes=row.notes,
            created_at=utc_iso(row.created_at) if row.created_at else None,
            updated_at=utc_iso(row.updated_at) if row.updated_at else None,
        )


class FinopsRowOut(BaseModel):
    project_id: str | None
    project: str
    amount: float
    currency: str
    deployments: int
    spend: float
    over_budget: bool


class FinopsTotalsOut(BaseModel):
    budget: float
    deployments: int
    spend: float
    projects: int


class FinopsOut(BaseModel):
    rows: list[FinopsRowOut]
    totals: FinopsTotalsOut
