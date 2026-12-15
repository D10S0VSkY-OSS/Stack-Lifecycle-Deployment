# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Scan results of one workspace (v2), narrowed to the caller's projects."""

from src.scans.infrastructure.models import ScanResult
from src.tenancy.infrastructure.scoped import ProjectScopedRepository


class SqlScans(ProjectScopedRepository):
    model = ScanResult

    def page(self, cursor: str | None, limit: int, target: str | None = None) -> list:
        query = self._query()
        if target:
            query = query.filter(ScanResult.target == target)
        return self.newest_first(cursor, limit, query)
