# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Keyset pages of the global users table, by id."""

from sqlalchemy.orm import Session

from src.shared_kernel.domain.errors import ValidationFailedError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.users.infrastructure.models import User


def _after(cursor: str | None) -> int:
    if cursor is None:
        return 0
    if not cursor.isdigit():
        raise ValidationFailedError("cursor is not valid", "INVALID_CURSOR")
    return int(cursor)


def _is_pending(row: User) -> bool:
    return "pending" in (row.role or [])


def users_page(db: Session, request: PageRequest, pending: bool) -> Page[User]:
    """Accounts (pending ones apart), id order.
    shortcut: the role is JSON, so pending is filtered in Python over every account
    after the cursor; index it as a column if installs reach thousands of users."""
    query = db.query(User).filter(User.id > _after(request.cursor)).order_by(User.id)
    rows = [row for row in query if _is_pending(row) == pending]
    return Page.of(rows[: request.limit + 1], request, lambda row: str(row.id))
