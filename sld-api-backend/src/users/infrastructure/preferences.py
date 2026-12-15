# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A user's own settings on their users row."""

from sqlalchemy.orm import Session

from src.users.infrastructure.models import User


def locale_saver(db: Session):
    """save(user_id, locale): the user's UI language; None clears it."""

    def save(user_id: int, locale: str | None) -> None:
        db.query(User).filter(User.id == user_id).update({User.locale: locale})
        db.commit()

    return save
