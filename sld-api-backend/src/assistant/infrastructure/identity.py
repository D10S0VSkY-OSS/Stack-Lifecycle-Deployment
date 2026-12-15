# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The asker's scope, from SLD's users."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.assistant.domain.model import Asker
from src.users.infrastructure import repositories as crud_users

ALL_SQUADS = "*"


def asker_of(db: Session, user) -> Asker:
    squads = frozenset(str(s) for s in user.squad or [])
    sees_all = crud_users.is_master(db, user) or ALL_SQUADS in squads
    return Asker(int(user.id), squads, sees_all)
