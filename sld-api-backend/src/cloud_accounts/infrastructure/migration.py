# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap step p5_09: every v1 provider row becomes a cloud account plus one binding.

The binding keeps the row's id (legacy_id), so v1 routes, scans and schedules that
point at it still find it. Secrets are decrypted with SLD_SECRET_VAULT and sealed again
as one document. A row already migrated is skipped, so running it twice changes nothing.
The old tables stay, frozen, until a later release drops them.
"""

import ast
import logging
import uuid

from cryptography.fernet import InvalidToken
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import Connection

from config.database import Base
from src.cloud_accounts.domain.providers import (
    AWS,
    CREDENTIALS,
    CUSTOM,
    LEGACY_TABLES,
    NO_ACCESS,
    UNCHECKED,
    spec_of,
)
from src.cloud_accounts.infrastructure.models import (
    SCOPE_CHECK,
    SCOPE_CHECK_NAME,
    CloudAccountBindingRow,
    CloudAccountRow,
)
from src.cloud_accounts.infrastructure.sealing import seal
from src.cloud_accounts.infrastructure.v1_accounts import legacy_name
from src.shared.security.vault import decrypt
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.domain.project import ALL_SQUADS
from src.tenancy.infrastructure import legacy_rows

log = logging.getLogger(__name__)
_accounts = CloudAccountRow.__table__
_bindings = CloudAccountBindingRow.__table__


def _credentials(provider: str, row) -> dict:
    if provider == CUSTOM:
        return ast.literal_eval(decrypt(row["configuration"])) if row["configuration"] else {}
    names = spec_of(provider).credentials
    return {name: decrypt(row[name]) for name in names if row.get(name)}


def _secrets(provider: str, row) -> tuple[str | None, str, str | None]:
    """(sealed, status, reason): a row the vault key no longer opens moves without
    secrets and says so, instead of stopping every start of the platform."""
    try:
        variables = {k: decrypt(v) for k, v in (row.get("extra_variables") or {}).items()}
        return seal(_credentials(provider, row), variables), UNCHECKED, None
    except InvalidToken, ValueError, SyntaxError:
        log.warning(
            "p5_09: %s row %s cannot be decrypted; moved without secrets", provider, row["id"]
        )
        return None, NO_ACCESS, "undecryptable"


def _account(provider: str, row) -> dict:
    sealed, status, reason = _secrets(provider, row)
    settings = {n: row[n] for n in spec_of(provider).settings if row.get(n) is not None}
    if provider == AWS:
        settings["use_irsa"] = bool(row.get("use_irsa"))
    return {
        "id": uuid.uuid4(),
        "workspace_id": row["workspace_id"],
        "provider": provider,
        "name": legacy_name(provider, row["id"], row["squad"], row["environment"]),
        "mode": CREDENTIALS,
        "region": row.get("default_region") if provider == AWS else None,
        "settings": settings,
        "sealed_secret": sealed,
        "status": status,
        "reason": reason,
        "created_at": row["created_at"] or utc_now(),
        "updated_at": row["updated_at"],
    }


def _binding(conn: Connection, provider: str, row, account_id: uuid.UUID) -> dict:
    workspace_id, squad = row["workspace_id"], row["squad"]
    shared = squad == ALL_SQUADS
    return {
        "id": uuid.uuid4(),
        "workspace_id": workspace_id,
        "account_id": account_id,
        "provider": provider,
        "project_id": None if shared else legacy_rows.ensure_project(conn, workspace_id, squad),
        "environment_id": legacy_rows.ensure_environment(conn, workspace_id, row["environment"]),
        "legacy_id": row["id"],
        "all_projects": False,  # v1 matched "*" literally, never as a wildcard
    }


def _migrated(conn: Connection, provider: str) -> set[int]:
    query = select(_bindings.c.legacy_id).where(_bindings.c.provider == provider)
    return set(conn.execute(query).scalars())


def migrate_provider_tables(conn: Connection) -> None:
    for provider, table_name in LEGACY_TABLES.items():
        table, done = Base.metadata.tables[table_name], _migrated(conn, provider)
        for row in conn.execute(select(table).order_by(table.c.id)).mappings().all():
            if row["id"] in done:
                continue
            account = _account(provider, row)
            conn.execute(_accounts.insert().values(**account))
            conn.execute(_bindings.insert().values(**_binding(conn, provider, row, account["id"])))
            log.info("p5_09: %s row %s -> account %s", provider, row["id"], account["id"])


def check_binding_scope(conn: Connection) -> None:
    """Step p5_10: the scope rule in the database too, on tables made before it existed.
    SQLite (unit tests) gets it from create_all and cannot add it later."""
    if conn.dialect.name != "postgresql":
        return
    found = {c["name"] for c in inspect(conn).get_check_constraints("cloud_account_bindings")}
    if SCOPE_CHECK_NAME not in found:
        conn.execute(
            text(
                f"ALTER TABLE cloud_account_bindings ADD CONSTRAINT {SCOPE_CHECK_NAME}"
                f" CHECK ({SCOPE_CHECK})"
            )
        )
