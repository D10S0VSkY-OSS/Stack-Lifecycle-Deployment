# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Governance policies and their runs, of one workspace (v2)."""

from src.policies.infrastructure import repositories as v1
from src.policies.infrastructure.models import Policy, PolicyRun
from src.tenancy.infrastructure.scoped import ProjectScopedRepository, RowRepository


class SqlGovernancePolicies(ProjectScopedRepository):
    model = Policy

    def latest_runs(self, ids: list[int]) -> dict:
        return v1.latest_run_per_policy(self._db, ids) if ids else {}


class SqlPolicyRuns(RowRepository):
    model = PolicyRun

    def of_policy(self, policy_id: int, cursor: str | None, limit: int) -> list[PolicyRun]:
        query = self._query().filter(PolicyRun.policy_id == policy_id)
        return self.newest_first(cursor, limit, query)
