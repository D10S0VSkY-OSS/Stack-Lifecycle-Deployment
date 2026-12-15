# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Pagination DTOs for the HTTP and MCP edges."""

from pydantic import BaseModel, Field

from src.shared_kernel.domain.pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, PageRequest


class PageQuery(BaseModel):
    cursor: str | None = Field(
        default=None, max_length=200, description="next_cursor of the previous page"
    )
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="page size")

    def request(self) -> PageRequest:
        return PageRequest(self.cursor, self.limit)


class PageOut[T](BaseModel):
    items: list[T]
    next_cursor: str | None = Field(description="opaque; pass it as cursor to get the next page")
