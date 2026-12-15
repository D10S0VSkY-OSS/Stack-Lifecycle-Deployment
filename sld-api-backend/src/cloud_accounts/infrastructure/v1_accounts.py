# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The v1 provider routes on cloud_accounts: one v1 row is one binding with an
environment (no project = squad "*"), its v1 id is the binding's legacy_id.

Runs in a v1 request session, so every query is already scoped to its workspace
(tenancy/infrastructure/v1_scope.py).
"""

import datetime

from sqlalchemy.orm import Session

from src.cloud_accounts.domain.providers import AWS, CREDENTIALS, UNCHECKED, uses_pod_role
from src.cloud_accounts.infrastructure.legacy_view import (
    LegacyRow,
    row_of,
    write_back,
)
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.cloud_accounts.infrastructure.pod_role import may_run_pod_role
from src.cloud_accounts.infrastructure.sql_accounts import next_legacy_id
from src.shared_kernel.domain.errors import ForbiddenError
from src.tenancy.domain.project import ALL_SQUADS
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow
from src.tenancy.infrastructure.v1_scope import current_workspace


def legacy_name(provider: str, legacy_id: int, squad: str, environment: str) -> str:
    """Unique by its id prefix, readable in v2 lists."""
    return f"{provider} #{legacy_id} {squad}/{environment}"[:120]


def _names(db: Session) -> tuple[dict, dict]:
    squads = {p.id: p.legacy_squad or p.slug for p in db.query(ProjectRow)}
    environments = {e.id: e.legacy_name or e.slug for e in db.query(EnvironmentRow)}
    return squads, environments


def _bindings(db: Session, provider: str):
    rows = CloudAccountBindingRow
    query = db.query(rows, CloudAccountRow).join(
        CloudAccountRow, CloudAccountRow.id == rows.account_id
    )
    return query.filter(rows.provider == provider, rows.environment_id.isnot(None))


def rows(db: Session, provider: str) -> list[LegacyRow]:
    """Every v1 row of a provider, newest id first, as v1 listed them."""
    squads, environments = _names(db)
    found = [
        row_of(
            account,
            b.legacy_id,
            squads.get(b.project_id, ALL_SQUADS),
            environments[b.environment_id],
        )
        for b, account in _bindings(db, provider)
    ]
    return sorted(found, key=lambda r: r.id, reverse=True)


def find(db: Session, provider: str, legacy_id: int) -> LegacyRow | None:
    return next((r for r in rows(db, provider) if r.id == legacy_id), None)


def _scope_ids(db: Session, squad: str, environment: str):
    conn, workspace_id = db.connection(), current_workspace(db)
    project_id = (
        None if squad == ALL_SQUADS else legacy_rows.ensure_project(conn, workspace_id, squad)
    )
    return project_id, legacy_rows.ensure_environment(conn, workspace_id, environment)


def _guard_pod_role(db: Session, provider: str, row: LegacyRow) -> None:
    keys = {"access_key_id": row.access_key_id, "secret_access_key": row.secret_access_key}
    settings = {"use_irsa": getattr(row, "use_irsa", False)}
    pod_role = uses_pod_role(provider, CREDENTIALS, settings, keys if provider == AWS else {})
    if pod_role and not may_run_pod_role(db, current_workspace(db)):
        raise ForbiddenError(
            "this workspace may not use the worker's pod role", "POD_ROLE_NOT_ALLOWED"
        )


def create(db: Session, provider: str, row: LegacyRow) -> LegacyRow:
    _guard_pod_role(db, provider, row)
    project_id, environment_id = _scope_ids(db, row.squad, row.environment)
    row.id = next_legacy_id(db, provider)
    row.created_at = row.created_at or datetime.datetime.now()
    account = CloudAccountRow(
        workspace_id=current_workspace(db),
        provider=provider,
        name=legacy_name(provider, row.id, row.squad, row.environment),
        mode=CREDENTIALS,
        status=UNCHECKED,
        created_at=row.created_at,
    )
    write_back(row, account)
    db.add(account)
    db.flush()
    db.add(
        CloudAccountBindingRow(
            workspace_id=account.workspace_id,
            account_id=account.id,
            provider=provider,
            project_id=project_id,
            environment_id=environment_id,
            legacy_id=row.id,
            all_projects=False,
        )
    )
    db.commit()
    return row_of(account, row.id, row.squad, row.environment)
