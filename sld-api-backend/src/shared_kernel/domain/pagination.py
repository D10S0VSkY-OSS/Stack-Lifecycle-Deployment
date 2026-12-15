# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Keyset pagination shared by every list: the cursor is the sort key of the last item."""

from collections.abc import Callable
from dataclasses import dataclass

MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50


@dataclass(frozen=True)
class PageRequest:
    cursor: str | None = None
    limit: int = DEFAULT_PAGE_SIZE

    def __post_init__(self) -> None:
        object.__setattr__(self, "limit", max(1, min(self.limit, MAX_PAGE_SIZE)))


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None

    @classmethod
    def of(cls, rows: list[T], request: PageRequest, key_of: Callable[[T], str]) -> Page[T]:
        """Build a page from up to limit + 1 rows; the extra row only says there is more."""
        items = rows[: request.limit]
        more = len(rows) > request.limit
        return cls(items, key_of(items[-1]) if more and items else None)
