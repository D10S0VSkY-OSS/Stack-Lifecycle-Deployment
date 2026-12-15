# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace scope for the v1 sessions, so the frozen v1 repositories need no rewrite.

A v1 request session carries its workspace in session.info. Every ORM read, update and
delete of a tenant table gets `workspace_id = :ws`; every new tenant row is stamped with
it, and squad / environment strings written through v1 get their project and environment
ids. Sessions without the key (bootstrap, v2, tests) are untouched: v2 scopes explicitly
through ScopedRepository.

Fail closed: a v1 session whose caller is not resolved yet raises on any tenant query;
a caller with no workspace reads nothing and writes nothing.
"""

import uuid
from functools import cache

from sqlalchemy import event, inspect
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from config.database import Base
from src.deploy.domain.state_key import new_state_key
from src.shared_kernel.infrastructure.tenant import (
    ENVIRONMENT_TABLES,
    PROJECT_TABLES,
    TENANT_TABLES,
)
from src.tenancy.domain.project import ALL_SQUADS
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.rls import scope_rows

SCOPE = "sld.workspace_id"
UNRESOLVED = "unresolved"  # v1 session before the caller is known
NOWHERE = uuid.UUID(int=0)  # a caller with no workspace: no row has this id
# Looked up by hash before any workspace is known (no RLS either).
UNSCOPED_READS = frozenset({"api_keys"})
_SCOPED_READS = frozenset(TENANT_TABLES) - UNSCOPED_READS


class WorkspaceScopeError(RuntimeError):
    """A tenant table was touched through v1 without a workspace."""


def current_workspace(session: Session) -> uuid.UUID:
    """The workspace a v1 session writes to; fails closed when it has none."""
    scope = session.info.get(SCOPE)
    if not isinstance(scope, uuid.UUID) or scope == NOWHERE:
        raise WorkspaceScopeError("this session works in no workspace")
    return scope


def expect_workspace(session: Session) -> None:
    session.info[SCOPE] = UNRESOLVED


def bind_workspace(session: Session, workspace_id: uuid.UUID | None) -> None:
    session.info[SCOPE] = workspace_id or NOWHERE
    scope_rows(session, workspace_id or NOWHERE)


@cache
def _tenant_models() -> tuple[type, ...]:
    return tuple(m.class_ for m in Base.registry.mappers if m.local_table.name in TENANT_TABLES)


def _filtered_models() -> tuple[type, ...]:
    return tuple(m for m in _tenant_models() if m.__table__.name in _SCOPED_READS)


def _touches_tenant_rows(state: ORMExecuteState) -> bool:
    return any(m.local_table.name in _SCOPED_READS for m in state.all_mappers)


@event.listens_for(Session, "do_orm_execute")
def _scope_statement(state: ORMExecuteState) -> None:
    scope = state.session.info.get(SCOPE)
    if scope is None or not (state.is_select or state.is_update or state.is_delete):
        return
    if scope == UNRESOLVED and _touches_tenant_rows(state):
        raise WorkspaceScopeError("tenant data read before the workspace was resolved")
    if scope == UNRESOLVED:
        return
    state.statement = state.statement.options(
        *(
            with_loader_criteria(model, lambda cls: cls.workspace_id == scope, include_aliases=True)
            for model in _filtered_models()
        )
    )


def _changed(row, *names: str) -> bool:
    state = inspect(row)
    return state.pending or any(state.attrs[n].history.has_changes() for n in names)


def _project(conn, workspace_id: uuid.UUID, row) -> None:
    shared = row.squad in (None, ALL_SQUADS)
    row.project_id = None if shared else legacy_rows.ensure_project(conn, workspace_id, row.squad)


def _environment(conn, workspace_id: uuid.UUID, row) -> None:
    env = row.environment
    row.environment_id = legacy_rows.ensure_environment(conn, workspace_id, env) if env else None


def _state_key(_conn, workspace_id: uuid.UUID, row) -> None:
    """Fixed at creation; renaming a deployment never moves its state."""
    row.state_key = row.state_key or new_state_key(workspace_id)


def _stack_projects(conn, workspace_id: uuid.UUID, row) -> None:
    row.project_ids = legacy_rows.project_ids_of(conn, workspace_id, row.squad_access or [])


# (tables, v1 columns that feed it, filler): what v1 writes as strings, P2 keeps as ids.
_LEGACY_COLUMNS = (
    (frozenset(PROJECT_TABLES), ("squad",), _project),
    (frozenset(ENVIRONMENT_TABLES), ("environment",), _environment),
    (frozenset({"deployments"}), (), _state_key),  # new rows only
    (frozenset({"stacks"}), ("squad_access",), _stack_projects),
)


def _map_legacy_columns(session: Session, row, workspace_id: uuid.UUID) -> None:
    table = row.__table__.name
    for tables, sources, fill in _LEGACY_COLUMNS:
        if table in tables and _changed(row, *sources):
            fill(session.connection(), workspace_id, row)


def _stamp(row, scope) -> None:
    if scope in (UNRESOLVED, NOWHERE):
        raise WorkspaceScopeError(f"cannot write {row.__table__.name} without a workspace")
    if row.workspace_id is None:
        row.workspace_id = scope
    if row.workspace_id != scope:
        raise WorkspaceScopeError(f"{row.__table__.name} row belongs to another workspace")


@event.listens_for(Session, "before_flush")
def _scope_writes(session: Session, _context, _instances) -> None:
    """New rows get the workspace; rows read before were already filtered by it."""
    scope = session.info.get(SCOPE)
    if scope is None:
        return
    models = _tenant_models()
    for row in session.new:
        if isinstance(row, models):
            _stamp(row, scope)
    if scope in (UNRESOLVED, NOWHERE):
        return
    for row in [*session.new, *session.dirty]:
        if isinstance(row, models):
            _map_legacy_columns(session, row, scope)
