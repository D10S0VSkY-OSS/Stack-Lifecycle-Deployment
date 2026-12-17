# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from src.opa_policies.infrastructure.models import OpaPolicyRow
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.infrastructure.scoped import ScopedRepository


class SqlOpaPolicies(ScopedRepository):
    model = OpaPolicyRow

    def all(self) -> list[OpaPolicyRow]:
        return self._query().order_by(OpaPolicyRow.name).all()

    def page(self, request: PageRequest) -> list[OpaPolicyRow]:
        """By name, unique in a workspace: the cursor is the last name seen."""
        query = self._query()
        if request.cursor:
            query = query.filter(OpaPolicyRow.name > request.cursor)
        return query.order_by(OpaPolicyRow.name).limit(request.limit + 1).all()

    def enabled(self) -> list[OpaPolicyRow]:
        return [row for row in self.all() if row.enabled]

    def find(self, policy_id) -> OpaPolicyRow | None:
        return self._query().filter(OpaPolicyRow.id == policy_id).first()

    def named(self, name: str) -> OpaPolicyRow | None:
        return self._query().filter(OpaPolicyRow.name == name).first()

    def create(self, **fields) -> OpaPolicyRow:
        """Flushed for its id; the caller commits once the engine holds it."""
        row = OpaPolicyRow(**fields)
        self._add(row)
        self._db.flush()
        return row

    def delete(self, row: OpaPolicyRow) -> None:
        self._db.delete(row)
        self._db.flush()

    def commit(self) -> None:
        self._db.commit()
