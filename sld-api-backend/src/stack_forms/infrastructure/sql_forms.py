# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Stack form overlays in SQL."""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy.orm import Session

from src.stack_forms.infrastructure.models import StackFormRow


class SqlStackForms:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, stack_id: int) -> dict[str, Any] | None:
        row = self._db.get(StackFormRow, stack_id)
        return row.overlay if row else None

    def save(self, stack_id: int, overlay: dict[str, Any], username: str) -> None:
        row = self._db.get(StackFormRow, stack_id) or StackFormRow(stack_id=stack_id)
        row.overlay = overlay
        row.updated_by = username
        row.updated_at = dt.datetime.now(dt.UTC).replace(tzinfo=None)
        self._db.add(row)
        self._db.commit()
