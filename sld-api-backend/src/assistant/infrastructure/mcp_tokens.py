# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Personal MCP tokens: an external MCP client (an IDE, a desktop agent) reading
one workspace as one user. Shown once, stored as a sha256, revocable.

A token lives SLD_MCP_TOKEN_DAYS (90 by default) and dies with its holder's
membership or account (revoke_all_of on removal and deactivation; checked on
use too). The token names the workspace and the user; MCP trades it at the API for that
user's delegation, so the scope is decided by the same Casbin policy as a chat
turn and follows role changes within one delegation's life (10 min).
"""

import hashlib
import hmac
import os
import secrets
import uuid
from datetime import timedelta

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Uuid, select
from sqlalchemy.engine import Connection

from config.database import Base
from src.shared_kernel.domain.clock import utc_now

PREFIX = "sldmt_"


class McpTokenRow(Base):
    __tablename__ = "mcp_tokens"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(80), nullable=False)
    key_id = Column(String(32), nullable=False, unique=True)
    secret_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    expires_at = Column(DateTime, nullable=False)
    last_used_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=True)


_table = McpTokenRow.__table__


def lifetime() -> timedelta:
    return timedelta(days=int(os.getenv("SLD_MCP_TOKEN_DAYS", "90")))


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def issue(conn: Connection, workspace_id: uuid.UUID, user_id: int, name: str) -> tuple:
    """(row id, the whole token): the token is answered once and never stored."""
    key_id, secret = secrets.token_hex(8), secrets.token_urlsafe(32)
    row_id = uuid.uuid4()
    conn.execute(
        _table.insert().values(
            id=row_id,
            workspace_id=workspace_id,
            user_id=user_id,
            name=name,
            key_id=key_id,
            secret_hash=_digest(secret),
            created_at=utc_now(),
            expires_at=utc_now() + lifetime(),
        )
    )
    return row_id, f"{PREFIX}{key_id}.{secret}"


def mine(conn: Connection, workspace_id: uuid.UUID, user_id: int) -> list:
    query = select(_table).where(
        _table.c.workspace_id == workspace_id,
        _table.c.user_id == user_id,
        _table.c.revoked_at.is_(None),
        _table.c.expires_at > utc_now(),
    )
    return list(conn.execute(query.order_by(_table.c.created_at)))


def revoke(conn: Connection, workspace_id: uuid.UUID, user_id: int, token_id) -> bool:
    """Only the holder revokes their own token; another's answers False (404)."""
    done = conn.execute(
        _table.update()
        .where(
            _table.c.id == token_id,
            _table.c.workspace_id == workspace_id,
            _table.c.user_id == user_id,
            _table.c.revoked_at.is_(None),
        )
        .values(revoked_at=utc_now())
    )
    return done.rowcount == 1


def revoke_all_of(conn: Connection, user_id: int, workspace_id=None) -> None:
    """A removed member's tokens in that workspace; a deactivated user's everywhere."""
    query = _table.update().where(_table.c.user_id == user_id, _table.c.revoked_at.is_(None))
    if workspace_id is not None:
        query = query.where(_table.c.workspace_id == workspace_id)
    conn.execute(query.values(revoked_at=utc_now()))


def holder_of(conn: Connection, token: str) -> tuple[uuid.UUID, int] | None:
    """(workspace, user) of a live token; None when unknown, wrong or revoked."""
    if not token.startswith(PREFIX) or "." not in token:
        return None
    key_id, secret = token[len(PREFIX) :].split(".", 1)
    row = conn.execute(select(_table).where(_table.c.key_id == key_id)).first()
    if row is None or row.revoked_at is not None or row.expires_at <= utc_now():
        return None
    if not hmac.compare_digest(row.secret_hash, _digest(secret)):
        return None
    conn.execute(_table.update().where(_table.c.id == row.id).values(last_used_at=utc_now()))
    return row.workspace_id, row.user_id
