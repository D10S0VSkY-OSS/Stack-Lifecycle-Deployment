# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Each workspace's assistant credential (decision 3): key id + secret.

Created with the workspace, rotated by its owner. The secret is stored hashed (MCP
checks it) and sealed with SLD's vault key (the assistant runtime reads it back to
call MCP). Shown once, when rotated. Read by key id before a workspace is known,
like api_keys: no RLS, every query names the workspace or the key.
"""

import hashlib
import hmac
import secrets
import uuid

from cryptography.fernet import Fernet
from sqlalchemy import Column, DateTime, ForeignKey, String, Text, Uuid, select
from sqlalchemy.engine import Connection

from config.api import settings
from config.database import Base
from src.shared_kernel.domain.clock import utc_now

PREFIX = "sldak_"


class AssistantCredentialRow(Base):
    __tablename__ = "assistant_credentials"
    workspace_id = Column(Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    key_id = Column(String(32), nullable=False, unique=True)
    secret_hash = Column(String(64), nullable=False)
    sealed_secret = Column(Text, nullable=False)
    rotated_at = Column(DateTime, nullable=False, default=utc_now)


_table = AssistantCredentialRow.__table__


def _fernet() -> Fernet:
    return Fernet(settings.SECRET_VAULT)


def issue(conn: Connection, workspace_id: uuid.UUID) -> str:
    """A new credential for the workspace (replacing any); answers it whole, once."""
    key_id, secret = secrets.token_hex(8), secrets.token_urlsafe(32)
    values = {
        "key_id": key_id,
        "secret_hash": hashlib.sha256(secret.encode()).hexdigest(),
        "sealed_secret": _fernet().encrypt(secret.encode()).decode(),
        "rotated_at": utc_now(),
    }
    found = select(_table.c.workspace_id).where(_table.c.workspace_id == workspace_id)
    if conn.execute(found).first():
        conn.execute(_table.update().where(_table.c.workspace_id == workspace_id).values(values))
    else:
        conn.execute(_table.insert().values(workspace_id=workspace_id, **values))
    return f"{PREFIX}{key_id}.{secret}"


def ensure(conn: Connection, workspace_id: uuid.UUID) -> None:
    """Every workspace has one (created with it; the bootstrap fills older ones)."""
    found = select(_table.c.key_id).where(_table.c.workspace_id == workspace_id)
    if conn.execute(found).first() is None:
        issue(conn, workspace_id)


def ensure_all(conn: Connection) -> None:
    from src.tenancy.infrastructure.models import WorkspaceRow

    for workspace_id in conn.execute(select(WorkspaceRow.__table__.c.id)).scalars().all():
        ensure(conn, workspace_id)


def bearer(conn: Connection, workspace_id: uuid.UUID) -> str | None:
    """The whole credential, for the runtime's call to MCP; None if it has none."""
    row = conn.execute(
        select(_table.c.key_id, _table.c.sealed_secret).where(_table.c.workspace_id == workspace_id)
    ).first()
    if row is None:
        return None
    return f"{PREFIX}{row.key_id}.{_fernet().decrypt(row.sealed_secret.encode()).decode()}"


def workspace_of(conn: Connection, token: str) -> uuid.UUID | None:
    """The workspace a presented credential belongs to; None when it is not valid."""
    if not token.startswith(PREFIX) or "." not in token:
        return None
    key_id, secret = token[len(PREFIX) :].split(".", 1)
    row = conn.execute(
        select(_table.c.workspace_id, _table.c.secret_hash).where(_table.c.key_id == key_id)
    ).first()
    digest = hashlib.sha256(secret.encode()).hexdigest()
    if row is None or not hmac.compare_digest(row.secret_hash, digest):
        return None
    return row.workspace_id


def key_of(conn: Connection, workspace_id: uuid.UUID):
    query = select(_table.c.key_id, _table.c.rotated_at).where(
        _table.c.workspace_id == workspace_id
    )
    return conn.execute(query).first()
