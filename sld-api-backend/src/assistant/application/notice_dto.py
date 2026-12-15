# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""API shapes of the assistant inbox."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field

from src.assistant.domain.notices import (
    MemberNotice,
    MemberState,
    NoticeFilter,
    NoticeKind,
    NoticeStatus,
    Severity,
)


class EvidenceOut(BaseModel):
    label: str
    href: str


class NoticeOut(BaseModel):
    id: str
    kind: NoticeKind
    severity: Severity
    status: NoticeStatus
    state: MemberState
    squad: str
    title: str
    body: str
    evidence: list[EvidenceOut]
    facts: dict[str, Any]
    first_seen: datetime
    last_seen: datetime
    resolved_at: datetime | None

    @classmethod
    def of(cls, seen: MemberNotice) -> NoticeOut:
        n = seen.notice
        return cls(
            id=n.id,
            kind=n.kind,
            severity=n.severity,
            status=n.status,
            state=seen.state,
            squad=n.squad,
            title=n.title,
            body=n.body,
            evidence=[EvidenceOut(label=e.label, href=e.href) for e in n.evidence],
            facts=n.facts,
            first_seen=n.first_seen,
            last_seen=n.last_seen,
            resolved_at=n.resolved_at,
        )


class NoticesQuery(BaseModel):
    kind: NoticeKind | None = None
    severity: Severity | None = None
    status: NoticeStatus | None = None
    state: MemberState | None = None
    """Empty hides what this user dismissed."""
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    cursor: Annotated[str, Field(pattern=r"^[0-9]{1,9}$")] | None = None

    def filter(self) -> NoticeFilter:
        return NoticeFilter(self.kind, self.severity, self.status, self.state)


class NoticePageOut(BaseModel):
    items: list[NoticeOut]
    next_cursor: str | None


class NoticeStateIn(BaseModel):
    state: MemberState


class UnreadOut(BaseModel):
    unread: int
