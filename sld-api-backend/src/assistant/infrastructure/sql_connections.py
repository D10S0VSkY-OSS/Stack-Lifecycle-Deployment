# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Each person's model connection in SQL, its secret sealed with SLD's vault key."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from cryptography.fernet import InvalidToken
from sqlalchemy.orm import Session

from config.database import SessionLocal
from src.assistant.domain.connection import ConnectionKind, ModelConnection
from src.assistant.infrastructure.models import ModelConnectionRow
from src.shared.security.vault import decrypt, encrypt

log = logging.getLogger(__name__)


class SqlConnections:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, user_id: int) -> ModelConnection | None:
        row = self._db.get(ModelConnectionRow, user_id)
        return _connection(row) if row else None

    def save(self, connection: ModelConnection) -> None:
        self._write(self._db.get(ModelConnectionRow, connection.user_id), connection)

    def swap(self, used: ModelConnection, fresh: ModelConnection) -> bool:
        row = self._db.get(
            ModelConnectionRow, used.user_id, with_for_update=True, populate_existing=True
        )
        stored = _connection(row) if row else None
        if stored is None or (stored.kind, stored.secret) != (used.kind, used.secret):
            self._db.rollback()
            return False
        self._write(row, fresh)
        return True

    def delete(self, user_id: int) -> None:
        self._db.query(ModelConnectionRow).filter_by(user_id=user_id).delete()
        self._db.commit()

    def _write(self, row: ModelConnectionRow | None, connection: ModelConnection) -> None:
        row = row or ModelConnectionRow(user_id=connection.user_id)
        row.kind, row.model = connection.kind.value, connection.model
        row.base_url, row.updated_at = connection.base_url, connection.updated_at
        row.sealed_secret = encrypt(connection.secret)
        self._db.add(row)
        self._db.commit()


def _connection(row: ModelConnectionRow) -> ModelConnection | None:
    try:
        secret = decrypt(row.sealed_secret)
    except InvalidToken:  # the vault key changed: the person has to connect again
        log.warning("model connection of user=%s cannot be unsealed", row.user_id)
        return None
    return ModelConnection(
        row.user_id, ConnectionKind(row.kind), secret, row.model, row.base_url, row.updated_at
    )


@contextmanager
def open_connections() -> Iterator[SqlConnections]:
    """A session of its own: a turn outlives the request's."""
    with SessionLocal() as db:
        yield SqlConnections(db)
