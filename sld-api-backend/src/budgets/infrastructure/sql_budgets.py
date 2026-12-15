# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Budgets of one workspace (v2) and the spend of its deployments per project."""

from sqlalchemy import Numeric, cast, func
from sqlalchemy.exc import IntegrityError

from src.budgets.infrastructure.models import Budget
from src.deploy.infrastructure.models import Deploy
from src.shared_kernel.domain.errors import ConflictError
from src.tenancy.infrastructure.scoped import ProjectScopedRepository


class SqlBudgets(ProjectScopedRepository):
    model = Budget

    def add(self, row: Budget) -> Budget:
        """A concurrent create of the same project's budget is a 409, nothing more."""
        try:
            return super().add(row)
        except IntegrityError:
            self._db.rollback()
            raise ConflictError("this project has a budget", "BUDGET_EXISTS") from None

    def of_project(self, project_id) -> Budget | None:
        return self._query().filter(Budget.project_id == project_id).first()

    def every(self) -> list[Budget]:
        return self._query().order_by(Budget.squad.asc()).all()

    def spend(self) -> list[dict]:
        """Deployments and summed monthly estimate per project, in SQL, in reach."""
        monthly = cast(Deploy.cost.op("->>")("monthly"), Numeric)
        query = self._db.query(
            Deploy.project_id,
            func.min(Deploy.squad).label("squad"),
            func.count(Deploy.id).label("deployments"),
            func.coalesce(func.sum(monthly), 0).label("spend"),
        ).filter(Deploy.workspace_id == self.workspace_id)
        if self._visible is not None:
            query = query.filter(Deploy.project_id.in_(self._visible))
        rows = query.group_by(Deploy.project_id).all()
        return [
            {
                "project_id": r.project_id,
                "squad": r.squad,
                "deployments": int(r.deployments or 0),
                "spend": float(r.spend or 0),
            }
            for r in rows
        ]
