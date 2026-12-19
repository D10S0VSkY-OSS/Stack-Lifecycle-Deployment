# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The repository where a workspace saves the stacks it composes (one, or none yet)."""

from src.stacks.infrastructure.models import StackMonorepo
from src.tenancy.infrastructure.scoped import ScopedRepository


class SqlMonorepos(ScopedRepository):
    model = StackMonorepo

    def url(self) -> str | None:
        row = self._query().first()
        return row.git_repo if row else None

    def choose(self, git_repo: str) -> None:
        row = self._query().first()
        if row is None:
            self._add(StackMonorepo(git_repo=git_repo))
        else:
            row.git_repo = git_repo
        self._db.commit()
