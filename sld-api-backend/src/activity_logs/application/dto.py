# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/activity (v2)."""

from pydantic import BaseModel, Field

from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso


class ActivityQuery(PageQuery):
    username: str | None = Field(default=None, max_length=100, description="only this user's")


class ActivityOut(BaseModel):
    id: str
    username: str
    action: str
    created_at: str | None

    @classmethod
    def of(cls, row) -> ActivityOut:
        when = None if row.created_at is None else utc_iso(row.created_at)
        return cls(id=str(row.id), username=row.username, action=row.action, created_at=when)
