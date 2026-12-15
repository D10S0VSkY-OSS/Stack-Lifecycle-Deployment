# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Base of every tenant repository: the workspace is fixed at construction, no unscoped query."""

import uuid

from sqlalchemy import and_, false, or_, true
from sqlalchemy.orm import Query, Session


def as_places(visible) -> set[tuple]:
    """Reach as (project, environment) places; a bare project id is the whole project."""
    return {v if isinstance(v, tuple) else (v, None) for v in visible}


def place_clause(project_column, environment_column, visible):
    """Rows inside one of the places (None in a slot: every one); no place, no row."""

    def inside(project, environment):
        pairs = ((project_column, project), (environment_column, environment))
        terms = [column == value for column, value in pairs if value is not None]
        return and_(*terms) if terms else true()

    return or_(false(), *(inside(p, e) for p, e in sorted(as_places(visible), key=str)))


class ScopedRepository:
    """Subclasses set model (a table with workspace_id) and only use _query and _add."""

    model: type

    def __init__(self, db: Session, workspace_id: uuid.UUID) -> None:
        if workspace_id is None:
            raise ValueError("a tenant repository needs a workspace")
        self._db = db
        self.workspace_id = workspace_id

    def _query(self) -> Query:
        return self._db.query(self.model).filter(self.model.workspace_id == self.workspace_id)

    def _add(self, row) -> None:
        row.workspace_id = self.workspace_id
        self._db.add(row)


class RowRepository(ScopedRepository):
    """A tenant table with an integer id: keyset pages, lookups and writes."""

    def newest_first(self, cursor: str | None, limit: int, query: Query | None = None) -> list:
        """limit + 1 rows after the cursor (the id of the last row seen), by id desc."""
        query = self._query() if query is None else query
        if cursor and cursor.isdigit():
            query = query.filter(self.model.id < int(cursor))
        return query.order_by(self.model.id.desc()).limit(limit + 1).all()

    def find(self, row_id: str):
        if not str(row_id).isdigit():
            return None
        return self._query().filter(self.model.id == int(row_id)).first()

    def create(self, **fields):
        """A new row with these values, stored as add stores it."""
        return self.add(self.model(**fields))

    def add(self, row):
        self._add(row)
        self._db.commit()
        self._db.refresh(row)
        return row

    def save(self) -> None:
        self._db.commit()

    def delete(self, row) -> None:
        self._db.delete(row)
        self._db.commit()


class ProjectScopedRepository(RowRepository):
    """A tenant table with project_id, narrowed to the projects the caller reaches.

    `visible`: project ids or (project, environment) places, None = every one. A place
    narrows rows that have an environment; elsewhere it counts as its project only when
    it is project-wide (an environment binding never opens a whole project's rows).
    A row without a project belongs to the whole workspace: only workspace-wide callers
    see it, unless the subclass sets `shared_rows` (v1 showed those rows to everyone).
    """

    shared_rows = False

    def __init__(self, db: Session, workspace_id: uuid.UUID, visible: set | None = None) -> None:
        super().__init__(db, workspace_id)
        self._visible = visible

    def _query(self) -> Query:
        query = super()._query()
        if self._visible is None:
            return query
        environment = getattr(self.model, "environment_id", None)
        if environment is None:
            whole = {p for p, e in as_places(self._visible) if p and e is None}
            reach = self.model.project_id.in_(whole)
        else:  # environment-scoped bindings reach their environment's rows only
            reach = place_clause(self.model.project_id, environment, self._visible)
        if self.shared_rows:
            reach = or_(reach, self.model.project_id.is_(None))
        return query.filter(reach)
