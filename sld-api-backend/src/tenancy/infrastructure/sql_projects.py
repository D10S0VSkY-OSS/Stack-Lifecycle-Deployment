# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Project and environment storage, always inside one workspace."""

import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError

from config.database import Base
from src.shared_kernel.domain.errors import ConflictError
from src.shared_kernel.domain.pagination import PageRequest
from src.shared_kernel.infrastructure.tenant import ENVIRONMENT_TABLES, PROJECT_TABLES
from src.tenancy.domain.project import CURSOR_SEPARATOR
from src.tenancy.domain.workspace import parse_workspace_id
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow
from src.tenancy.infrastructure.scoped import ScopedRepository


class _Rows(ScopedRepository):
    """Shared writes: one commit each, a unique clash becomes 409 SLUG_TAKEN."""

    def _save(self, row, slug: str):
        try:
            self._db.flush()
            self._db.commit()
        except IntegrityError as err:
            self._db.rollback()
            raise ConflictError(f"slug {slug} is taken", "SLUG_TAKEN") from err
        return row

    def create(self, **fields):
        row = self.model(**fields)
        self._add(row)
        return self._save(row, row.slug)

    def update(self, row, changes: dict):
        for name, value in changes.items():
            setattr(row, name, value)
        return self._save(row, row.slug)

    def delete(self, row) -> None:
        self._db.delete(row)
        self._db.commit()

    def _referenced(self, column: str, tables: tuple[str, ...], row_id: uuid.UUID) -> bool:
        for name in tables:
            table = Base.metadata.tables[name]
            used = select(func.count()).where(
                table.c.workspace_id == self.workspace_id, table.c[column] == row_id
            )
            if self._db.execute(used).scalar():
                return True
        return False


# Cloud account bindings point at projects and environments too (plain foreign keys).
BOUND = ("cloud_account_bindings",)


class SqlProjects(_Rows):
    model = ProjectRow

    def find(self, ref: str) -> ProjectRow | None:
        """By id or slug."""
        project_id = parse_workspace_id(ref)
        column = ProjectRow.id if project_id else ProjectRow.slug
        return self._query().filter(column == (project_id or ref)).first()

    def page(self, page: PageRequest, only: set[uuid.UUID] | None = None) -> list[ProjectRow]:
        """only: the projects the caller's bindings reach (None: every one)."""
        query = self._query()
        if only is not None:
            query = query.filter(ProjectRow.id.in_(only))
        if page.cursor:
            query = query.filter(ProjectRow.slug > page.cursor)
        return query.order_by(ProjectRow.slug).limit(page.limit + 1).all()

    def in_use(self, row: ProjectRow) -> bool:
        """Rows, stacks or project environments still point at it."""
        if self._referenced("project_id", (*PROJECT_TABLES, *BOUND), row.id):
            return True
        if self._db.query(EnvironmentRow.id).filter(EnvironmentRow.project_id == row.id).first():
            return True
        stacks = Base.metadata.tables["stacks"]
        allowed = select(stacks.c.project_ids).where(stacks.c.workspace_id == self.workspace_id)
        return any(str(row.id) in (ids or []) for ids in self._db.execute(allowed).scalars())


class SqlEnvironments(_Rows):
    model = EnvironmentRow

    def find(self, ref: str) -> EnvironmentRow | None:
        """By id only: one slug can exist shared and in several projects."""
        environment_id = parse_workspace_id(ref)
        if environment_id is None:
            return None
        return self._query().filter(EnvironmentRow.id == environment_id).first()

    def page(
        self, page: PageRequest, projects: set[uuid.UUID] | None = None
    ) -> list[EnvironmentRow]:
        """projects: shared environments plus those of these projects (None: every one)."""
        query = self._query()
        if projects is not None:
            shared = EnvironmentRow.project_id.is_(None)
            query = query.filter(or_(shared, EnvironmentRow.project_id.in_(projects)))
        if page.cursor:
            slug, _, last_id = page.cursor.partition(CURSOR_SEPARATOR)
            after = and_(EnvironmentRow.slug == slug, EnvironmentRow.id > _uuid(last_id))
            query = query.filter(or_(EnvironmentRow.slug > slug, after))
        order = (EnvironmentRow.slug, EnvironmentRow.id)
        return query.order_by(*order).limit(page.limit + 1).all()

    def in_use(self, row: EnvironmentRow) -> bool:
        return self._referenced("environment_id", (*ENVIRONMENT_TABLES, *BOUND), row.id)


def _uuid(value: str) -> uuid.UUID:
    """A tampered cursor sorts after everything rather than failing."""
    return parse_workspace_id(value) or uuid.UUID(int=(1 << 128) - 1)
