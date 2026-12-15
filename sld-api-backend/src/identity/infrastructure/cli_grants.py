# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Pending CLI sign-ins: hashes of both codes, never the codes. Created by create_all."""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Session

from config.database import Base
from src.identity.domain.cli_login import APPROVED, ISSUED, PENDING, digest, normalized
from src.shared_kernel.domain.clock import utc_now
from src.users.infrastructure import models as _users  # noqa: F401  (FK target)


class CliGrantRow(Base):
    __tablename__ = "cli_grants"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    device_hash = Column(String(64), nullable=False, unique=True)
    user_hash = Column(String(64), nullable=False, unique=True)
    status = Column(String(10), nullable=False, default=PENDING)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    client = Column(String(80), nullable=False, default="cs")
    requested_from = Column(String(64), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=utc_now)
    expires_at = Column(DateTime, nullable=False)
    last_poll = Column(DateTime, nullable=True)


class SqlCliGrants:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, **fields) -> None:
        self._db.query(CliGrantRow).filter(CliGrantRow.expires_at < utc_now()).delete()
        self._db.add(CliGrantRow(**fields))
        self._db.commit()

    def by_device_code(self, code: str) -> CliGrantRow | None:
        return self._db.query(CliGrantRow).filter_by(device_hash=digest(code)).first()

    def by_user_code(self, code: str) -> CliGrantRow | None:
        return self._db.query(CliGrantRow).filter_by(user_hash=digest(normalized(code))).first()

    def save(self) -> None:
        self._db.commit()

    def move(self, row: CliGrantRow, start: str, end: str, user_id: int | None = None) -> bool:
        """start -> end in one UPDATE while still live: true only for the one caller that
        made the change, so two racing requests cannot both decide or both get a token."""
        query = self._db.query(CliGrantRow).filter(
            CliGrantRow.id == row.id,
            CliGrantRow.status == start,
            CliGrantRow.expires_at > utc_now(),
        )
        changed = query.update({"status": end, "user_id": user_id}, synchronize_session=False)
        self._db.commit()
        return changed == 1

    def claim(self, row: CliGrantRow) -> bool:
        return self.move(row, APPROVED, ISSUED, row.user_id)
