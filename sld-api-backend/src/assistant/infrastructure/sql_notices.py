# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Notices in SQL: synced per kind by key, read per user, filtered by the reader's squads."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from src.assistant.domain.notices import (
    Candidate,
    Evidence,
    MemberNotice,
    MemberState,
    Notice,
    NoticeFilter,
    NoticeKind,
    NoticePage,
    NoticeStatus,
    Reader,
    Severity,
)
from src.assistant.infrastructure.models import NoticeRow, NoticeStateRow

STATE = func.coalesce(NoticeStateRow.state, MemberState.UNREAD.value)
# Which member states each filter value shows; None hides only what was dismissed.
STATE_FILTERS = {
    None: STATE != MemberState.DISMISSED.value,
    MemberState.UNREAD: STATE == MemberState.UNREAD.value,
    MemberState.READ: STATE == MemberState.READ.value,
    MemberState.DISMISSED: STATE == MemberState.DISMISSED.value,
}


def _notice(row: NoticeRow) -> Notice:
    return Notice(
        id=row.id,
        key=row.key,
        kind=NoticeKind(row.kind),
        squad=row.squad,
        severity=Severity(row.severity),
        status=NoticeStatus(row.status),
        title=row.title,
        body=row.body,
        evidence=tuple(Evidence(**e) for e in row.evidence or []),
        facts=dict(row.facts or {}),
        first_seen=row.first_seen,
        last_seen=row.last_seen,
        resolved_at=row.resolved_at,
    )


def _fill(row: NoticeRow, found: Candidate, now: datetime) -> None:
    row.squad, row.severity = found.squad, found.severity.value
    row.title, row.body = found.title, found.body
    row.evidence = [{"label": e.label, "href": e.href} for e in found.evidence]
    row.facts, row.last_seen = found.facts, now


class SqlNotices:
    def __init__(self, db: Session) -> None:
        self._db = db

    def sync(self, kind: NoticeKind, found: list[Candidate], now: datetime) -> None:
        rows = self._db.query(NoticeRow).filter(NoticeRow.kind == kind.value).all()
        known = {row.key: row for row in rows}
        for candidate in found:
            row = known.pop(candidate.key, None)
            if row is None:
                row = NoticeRow(
                    id=uuid.uuid4().hex,
                    kind=kind.value,
                    key=candidate.key,
                    first_seen=now,
                    status=NoticeStatus.OPEN.value,
                )
                self._db.add(row)
            elif row.status == NoticeStatus.RESOLVED.value:
                self._reopen(row)
            _fill(row, candidate, now)
        for gone in known.values():
            if gone.status == NoticeStatus.OPEN.value:
                gone.status, gone.resolved_at = NoticeStatus.RESOLVED.value, now
        self._db.commit()

    def _reopen(self, row: NoticeRow) -> None:
        """It came back: everyone sees it as new again."""
        row.status, row.resolved_at = NoticeStatus.OPEN.value, None
        self._db.query(NoticeStateRow).filter(NoticeStateRow.notice_id == row.id).delete()

    def _visible(self, reader: Reader):
        joined = and_(
            NoticeStateRow.notice_id == NoticeRow.id, NoticeStateRow.user_id == reader.user_id
        )
        query = self._db.query(NoticeRow, STATE).outerjoin(NoticeStateRow, joined)
        if reader.squads is not None:
            query = query.filter(NoticeRow.squad.in_(sorted(reader.squads)))
        return query

    def page(
        self, reader: Reader, where: NoticeFilter, cursor: str | None, limit: int
    ) -> NoticePage:
        query = self._visible(reader).filter(STATE_FILTERS[where.state])
        for column, value in (
            (NoticeRow.kind, where.kind),
            (NoticeRow.severity, where.severity),
            (NoticeRow.status, where.status),
        ):
            query = query.filter(column == value.value) if value else query
        offset = int(cursor or 0)
        rows = (
            query.order_by(NoticeRow.last_seen.desc(), NoticeRow.id)
            .offset(offset)
            .limit(limit + 1)
            .all()
        )
        items = [MemberNotice(_notice(row), MemberState(state)) for row, state in rows[:limit]]
        more = str(offset + limit) if len(rows) > limit else None
        return NoticePage(items, more)

    def get(self, reader: Reader, notice_id: str) -> MemberNotice | None:
        found = self._visible(reader).filter(NoticeRow.id == notice_id).first()
        return MemberNotice(_notice(found[0]), MemberState(found[1])) if found else None

    def set_state(self, notice_id: str, user_id: int, state: MemberState, now: datetime) -> None:
        row = self._db.get(NoticeStateRow, (notice_id, user_id))
        row = row or NoticeStateRow(notice_id=notice_id, user_id=user_id)
        row.state, row.updated_at = state.value, now
        self._db.add(row)
        self._db.commit()

    def unread(self, reader: Reader) -> int:
        query = self._visible(reader).filter(
            NoticeRow.status == NoticeStatus.OPEN.value,
            STATE == MemberState.UNREAD.value,
        )
        return query.count()
