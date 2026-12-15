# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Stacks of one workspace (v2), newest first."""

from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.scoped import ScopedRepository


class SqlStacks(ScopedRepository):
    model = Stack

    def newest_first(self, cursor: str | None) -> list[Stack]:
        """Every stack after the cursor: visibility is per stack (project_ids is JSON).
        shortcut: filters in Python, fine for hundreds of stacks; page in SQL past that."""
        query = self._query()
        if cursor and cursor.isdigit():
            query = query.filter(Stack.id < int(cursor))
        return query.order_by(Stack.id.desc()).all()

    def find(self, stack_id: str) -> Stack | None:
        if not str(stack_id).isdigit():
            return None
        return self._query().filter(Stack.id == int(stack_id)).first()

    def named(self, name: str) -> Stack | None:
        return self._query().filter(Stack.stack_name == name).first()

    def delete(self, row: Stack) -> None:
        self._db.delete(row)
        self._db.commit()
