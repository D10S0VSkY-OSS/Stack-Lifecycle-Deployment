# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the apply gate looks at: its setting, the stack's scans and the squad's costs."""

from sqlalchemy.orm import Session

from src.appsettings.infrastructure.repositories import resolve
from src.budgets.infrastructure import repositories as crud_budgets
from src.deploy.infrastructure import repositories as crud_deploys
from src.scans.infrastructure import repositories as crud_scans


class SqlApplyGate:
    def __init__(self, db: Session) -> None:
        self._db = db

    def enforced(self) -> bool:
        gate = (resolve(self._db, "SLD_APPLY_GATE", "warn") or "warn").strip().lower()
        return gate == "enforce"

    def scan_summary(self, stack_name: str) -> str | None:
        for scan in crud_scans.get_all_scans(self._db):
            static = scan.scanner in ("checkov", "trivy")
            if scan.target == stack_name and static and scan.status == "SUCCESS":
                return scan.summary
        return None

    def budget_of(self, squad: str) -> float | None:
        budget = crud_budgets.get_budget_by_squad(self._db, squad)
        return budget.amount if budget else None

    def costs_of(self, squad: str) -> list:
        return [d.cost for d in crud_deploys.get_all_deploys_by_squad(self._db, [squad])]
