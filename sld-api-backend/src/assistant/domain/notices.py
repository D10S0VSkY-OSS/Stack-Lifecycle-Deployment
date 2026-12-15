# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Assistant notices: what a driver found in SLD, owned by a squad, read or dismissed per user."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol


class NoticeKind(StrEnum):
    """One per driver: a driver owns, and resolves, only the notices of its kind."""

    FAILED_DEPLOYMENT = "failed_deployment"
    DRIFT_DETECTED = "drift_detected"
    POLICY_VIOLATION = "policy_violation"
    SCHEDULE_RUN_FAILED = "schedule_run_failed"
    COST_SPIKE = "cost_spike"


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    HIGH = "high"


class NoticeStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


class MemberState(StrEnum):
    UNREAD = "unread"
    READ = "read"
    DISMISSED = "dismissed"


@dataclass(frozen=True)
class Evidence:
    """A link into the SLD web where the facts can be checked."""

    label: str
    href: str


@dataclass(frozen=True)
class Candidate:
    """What a driver detected this time. `key` identifies the same situation across runs."""

    key: str
    kind: NoticeKind
    squad: str
    severity: Severity
    title: str
    body: str
    evidence: tuple[Evidence, ...] = ()
    facts: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Notice:
    id: str
    key: str
    kind: NoticeKind
    squad: str
    severity: Severity
    status: NoticeStatus
    title: str
    body: str
    evidence: tuple[Evidence, ...]
    facts: dict[str, Any]
    first_seen: datetime
    last_seen: datetime
    resolved_at: datetime | None


@dataclass(frozen=True)
class MemberNotice:
    """A notice as one user sees it."""

    notice: Notice
    state: MemberState


@dataclass(frozen=True)
class NoticeFilter:
    kind: NoticeKind | None = None
    severity: Severity | None = None
    status: NoticeStatus | None = None
    state: MemberState | None = None
    """None hides what the user dismissed; DISMISSED shows only that."""


@dataclass(frozen=True)
class Reader:
    """Who reads the inbox: the user and their squads (None = every squad)."""

    user_id: int
    squads: frozenset[str] | None


@dataclass(frozen=True)
class NoticePage:
    items: list[MemberNotice]
    next_cursor: str | None


class NoticeStore(Protocol):
    def sync(self, kind: NoticeKind, found: list[Candidate], now: datetime) -> None:
        """Create or refresh what was found; resolve open notices of `kind` no longer found."""
        ...

    def page(
        self, reader: Reader, where: NoticeFilter, cursor: str | None, limit: int
    ) -> NoticePage: ...

    def get(self, reader: Reader, notice_id: str) -> MemberNotice | None: ...

    def set_state(
        self, notice_id: str, user_id: int, state: MemberState, now: datetime
    ) -> None: ...

    def unread(self, reader: Reader) -> int:
        """Open notices the user has neither read nor dismissed."""
        ...
