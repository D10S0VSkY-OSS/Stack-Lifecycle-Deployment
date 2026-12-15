# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Chat history in SQL; every query is filtered by its owner."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.assistant.domain.conversations import Conversation, ConversationSummary
from src.assistant.infrastructure.models import ConversationRow


class SqlConversations:
    def __init__(self, db: Session) -> None:
        self._db = db

    def _mine(self, user_id: int):
        return self._db.query(ConversationRow).filter(ConversationRow.user_id == user_id)

    def summaries(self, user_id: int) -> list[ConversationSummary]:
        rows = self._mine(user_id).order_by(ConversationRow.updated_at.desc()).all()
        return [ConversationSummary(r.id, r.title, r.updated_at) for r in rows]

    def get(self, user_id: int, conversation_id: str) -> Conversation | None:
        row = self._mine(user_id).filter(ConversationRow.id == conversation_id).first()
        if row is None:
            return None
        return Conversation(row.id, row.title, list(row.messages or []), row.updated_at)

    def save(self, user_id: int, conversation: Conversation, keep: int) -> None:
        row = self._db.get(ConversationRow, (user_id, conversation.id))
        if row is None:
            row = ConversationRow(user_id=user_id, id=conversation.id)
            self._db.add(row)
        row.title = conversation.title
        row.messages = conversation.messages
        row.updated_at = conversation.updated_at
        self._db.flush()
        stale = self._mine(user_id).order_by(ConversationRow.updated_at.desc()).offset(keep)
        for old in stale.all():
            self._db.delete(old)
        self._db.commit()

    def delete(self, user_id: int, conversation_id: str) -> bool:
        gone = self._mine(user_id).filter(ConversationRow.id == conversation_id).delete()
        self._db.commit()
        return bool(gone)
