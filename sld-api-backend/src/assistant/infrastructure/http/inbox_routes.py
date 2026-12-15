# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HTTP edge of the assistant inbox and of the companion's look: each user for themselves."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.assistant.application import notices
from src.assistant.application.look_dto import LookIo
from src.assistant.application.notice_dto import (
    NoticeOut,
    NoticePageOut,
    NoticesQuery,
    NoticeStateIn,
    UnreadOut,
)
from src.assistant.domain.model import utc_now
from src.assistant.domain.notices import Reader
from src.assistant.infrastructure.identity import asker_of
from src.assistant.infrastructure.sql_facts import SqlCostBaselines, SqlSldFacts
from src.assistant.infrastructure.sql_looks import SqlLooks
from src.assistant.infrastructure.sql_notices import SqlNotices
from src.shared.security import deps

router = APIRouter()


def reader(
    current_user=Depends(deps.get_current_active_user), db: Session = Depends(deps.get_db)
) -> Reader:
    asker = asker_of(db, current_user)
    return Reader(asker.user_id, None if asker.sees_all else asker.squads)


def fresh_store(db: Session = Depends(deps.get_db)) -> SqlNotices:
    """The inbox, refreshed from SLD data first when the last refresh is a minute old."""
    store = SqlNotices(db)
    notices.refresh_if_due(
        lambda: notices.refresh(SqlSldFacts(db), SqlCostBaselines(db), store, utc_now())
    )
    return store


Store = Annotated[SqlNotices, Depends(fresh_store)]
Me = Annotated[Reader, Depends(reader)]


@router.get("/notices", summary="Your assistant notices")
def list_notices(me: Me, store: Store, query: Annotated[NoticesQuery, Depends()]) -> NoticePageOut:
    page = notices.list_notices(store, me, query.filter(), query.cursor, query.limit)
    return NoticePageOut(items=[NoticeOut.of(n) for n in page.items], next_cursor=page.next_cursor)


@router.get("/notices/unread", summary="How many open notices you have not read")
def unread_notices(me: Me, store: Store) -> UnreadOut:
    return UnreadOut(unread=notices.count_unread(store, me))


@router.get("/notices/{notice_id}", summary="One notice")
def get_notice(notice_id: str, me: Me, db: Session = Depends(deps.get_db)) -> NoticeOut:
    try:
        return NoticeOut.of(notices.get_notice(SqlNotices(db), me, notice_id))
    except LookupError:
        raise HTTPException(status_code=404, detail="Notice not found") from None


@router.put("/notices/{notice_id}/state", summary="Mark a notice read, unread or dismissed")
def set_notice_state(
    notice_id: str, data: NoticeStateIn, me: Me, db: Session = Depends(deps.get_db)
) -> NoticeOut:
    try:
        changed = notices.set_notice_state(SqlNotices(db), me, notice_id, data.state, utc_now())
    except LookupError:
        raise HTTPException(status_code=404, detail="Notice not found") from None
    return NoticeOut.of(changed)


@router.get("/look", summary="Your companion's look")
def get_look(
    current_user=Depends(deps.get_current_active_user), db: Session = Depends(deps.get_db)
) -> LookIo:
    return LookIo.of(SqlLooks(db).get(int(current_user.id)))


@router.put("/look", summary="Change your companion's look")
def update_look(
    data: LookIo,
    current_user=Depends(deps.get_current_active_user),
    db: Session = Depends(deps.get_db),
) -> LookIo:
    looks = SqlLooks(db)
    looks.put(int(current_user.id), data.look())
    return LookIo.of(looks.get(int(current_user.id)))
