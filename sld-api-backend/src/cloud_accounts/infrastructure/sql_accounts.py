# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cloud accounts and their bindings inside one workspace; there is no unscoped query."""

import uuid
from collections.abc import Callable

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from config.api import settings
from src.cloud_accounts.domain.providers import KUBE, LEGACY_TABLES, SSH, VSPHERE
from src.cloud_accounts.infrastructure.models import (
    KUBE_LEGACY_IDS,
    SSH_LEGACY_IDS,
    VSPHERE_LEGACY_IDS,
    CloudAccountBindingRow,
    CloudAccountRow,
)
from src.cloud_accounts.infrastructure.pod_role import allowlisted
from src.cloud_accounts.infrastructure.sealing import seal, unseal
from src.deploy.infrastructure.models import Deploy
from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.domain.workspace import parse_workspace_id
from src.tenancy.infrastructure.scoped import ScopedRepository

STACK_PREFIXES = {
    "aws": settings.AWS_PREFIX,
    "gcp": settings.GCLOUD_PREFIX,
    "azure": settings.AZURE_PREFIX,
    "custom": settings.CUSTOM_PREFIX,
    SSH: settings.VPS_PREFIX,
    KUBE: settings.KUBE_PREFIX,
    VSPHERE: settings.VSPHERE_PREFIX,
}
# The sequence each provider's v1 ids come from: its v1 table's, or one of its own.
SEQUENCES = {p: f"pg_get_serial_sequence('{t}', 'id')" for p, t in LEGACY_TABLES.items()}
SEQUENCES[SSH] = f"'{SSH_LEGACY_IDS.name}'"
SEQUENCES[KUBE] = f"'{KUBE_LEGACY_IDS.name}'"
SEQUENCES[VSPHERE] = f"'{VSPHERE_LEGACY_IDS.name}'"


def _next_from_sequence(db: Session, provider: str) -> int:
    """The v1 table's own id sequence: ids keep counting where v1 left them."""
    return db.execute(text(f"SELECT nextval({SEQUENCES[provider]})")).scalar()


def _next_after_max(db: Session, provider: str) -> int:
    """SQLite, unit tests only: one writer."""
    # Every workspace's ids: on the connection, past the v1 session's workspace filter.
    rows = CloudAccountBindingRow.__table__
    query = select(func.max(rows.c.legacy_id)).where(rows.c.provider == provider)
    return (db.connection().execute(query).scalar() or 0) + 1


def _same(column, value):
    return column.is_(None) if value is None else column == value


NEXT_LEGACY_ID: dict[str, Callable[[Session, str], int]] = {
    "postgresql": _next_from_sequence,
    "sqlite": _next_after_max,
}


def next_legacy_id(db: Session, provider: str) -> int:
    return NEXT_LEGACY_ID[db.get_bind().dialect.name](db, provider)


class SqlCloudAccounts(ScopedRepository):
    model = CloudAccountRow

    def page(
        self, request: PageRequest, only: set[uuid.UUID] | None = None
    ) -> list[CloudAccountRow]:
        """only: the account ids the caller may see (None: every one)."""
        query = self._query()
        if only is not None:
            query = query.filter(CloudAccountRow.id.in_(only))
        if request.cursor:
            query = query.filter(CloudAccountRow.name > request.cursor)
        return query.order_by(CloudAccountRow.name).limit(request.limit + 1).all()

    def every(self) -> list[CloudAccountRow]:
        return self._query().order_by(CloudAccountRow.name).all()

    def find(self, ref: str) -> CloudAccountRow | None:
        account_id = parse_workspace_id(ref)
        if account_id is None:
            return None
        return self._query().filter(CloudAccountRow.id == account_id).first()

    def name_taken(self, name: str, but: uuid.UUID | None = None) -> bool:
        query = self._query().filter(CloudAccountRow.name == name, CloudAccountRow.id != but)
        return query.first() is not None

    def create(self, credentials: dict, variables: dict, **fields) -> CloudAccountRow:
        return self.add(CloudAccountRow(sealed_secret=seal(credentials, variables), **fields))

    def secrets_of(self, row: CloudAccountRow) -> tuple[dict, dict]:
        return unseal(row.sealed_secret)

    def store_secrets(self, row: CloudAccountRow, credentials: dict, variables: dict) -> None:
        row.sealed_secret = seal(credentials, variables)

    def add(self, row: CloudAccountRow) -> CloudAccountRow:
        self._add(row)
        self._db.flush()
        return row

    def delete(self, row: CloudAccountRow) -> None:
        self._bindings().filter(CloudAccountBindingRow.account_id == row.id).delete()
        self._db.delete(row)

    def commit(self) -> None:
        self._db.commit()

    def _bindings(self):
        rows = CloudAccountBindingRow
        return self._db.query(rows).filter(rows.workspace_id == self.workspace_id)

    def bindings_of(self, account_id: uuid.UUID) -> list[CloudAccountBindingRow]:
        rows = CloudAccountBindingRow
        return self._bindings().filter(rows.account_id == account_id).all()

    def all_bindings(self) -> list[CloudAccountBindingRow]:
        return self._bindings().all()

    def bindings_for(self, provider: str) -> list[CloudAccountBindingRow]:
        return self._bindings().filter(CloudAccountBindingRow.provider == provider).all()

    def pod_role_allowed(self) -> bool:
        """New IRSA accounts: only workspaces the operator listed (not default)."""
        return allowlisted(self.workspace_id)

    def bind(self, account: CloudAccountRow, scope: tuple) -> CloudAccountBindingRow:
        """scope: (project_id, environment_id, all_projects)."""
        project_id, environment_id, all_projects = scope
        row = CloudAccountBindingRow(
            workspace_id=self.workspace_id,
            account_id=account.id,
            provider=account.provider,
            project_id=project_id,
            environment_id=environment_id,
            all_projects=all_projects,
            legacy_id=next_legacy_id(self._db, account.provider),
        )
        self._db.add(row)
        self._db.flush()
        return row

    def unbind(self, row: CloudAccountBindingRow) -> None:
        self._db.delete(row)
        self._db.flush()

    def scope_taken(self, provider: str, scope: tuple, but=None) -> bool:
        project_id, environment_id, all_projects = scope
        rows = CloudAccountBindingRow
        query = self._bindings().filter(
            rows.provider == provider,
            rows.all_projects.is_(all_projects),
            _same(rows.project_id, project_id),
            _same(rows.environment_id, environment_id),
        )
        return query.filter(rows.account_id != but).first() is not None

    def used_by_deployments(self, row: CloudAccountBindingRow) -> bool:
        """A deployment of this provider inside the binding's scope would lose its account."""
        query = self._db.query(Deploy.id).filter(Deploy.workspace_id == self.workspace_id)
        prefixes = STACK_PREFIXES[row.provider]
        query = query.filter(func.lower(Deploy.stack_name).like(f"%{prefixes[0]}%"))
        if not row.all_projects:
            query = query.filter(_same(Deploy.project_id, row.project_id))
        if row.environment_id:
            query = query.filter(Deploy.environment_id == row.environment_id)
        return query.first() is not None

    def settle(self, account_id: uuid.UUID, seen_task: str, values: dict) -> bool:
        """Write a check's outcome only if no newer check replaced the one seen."""
        rows = CloudAccountRow
        done = self._db.execute(
            update(rows)
            .where(rows.workspace_id == self.workspace_id, rows.id == account_id)
            .where(rows.check_task_id == seen_task)
            .values(**values)
        )
        self._db.commit()
        return done.rowcount == 1
