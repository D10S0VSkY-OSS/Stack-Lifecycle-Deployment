# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Each user's companion look in SQL."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.assistant.domain.look import THEME_COLOUR, Look, look_of
from src.assistant.infrastructure.models import LookRow


class SqlLooks:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, user_id: int) -> Look:
        row = self._db.get(LookRow, user_id)
        return look_of(row.type if row else None)

    def put(self, user_id: int, look: Look) -> None:
        row = self._db.get(LookRow, user_id) or LookRow(user_id=user_id)
        # The avatar lives in `type`; colour, finish and accessory are retired (left as is).
        row.type, row.color = look.avatar, row.color or THEME_COLOUR
        self._db.add(row)
        self._db.commit()
