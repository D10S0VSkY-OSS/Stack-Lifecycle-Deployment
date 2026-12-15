# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of the chat history: list, reopen, save and delete one's own conversations."""

from __future__ import annotations

from typing import Any

from src.assistant.domain.conversations import (
    KEPT_CONVERSATIONS,
    Conversation,
    ConversationStore,
    ConversationSummary,
)
from src.assistant.domain.model import utc_now


def list_conversations(store: ConversationStore, user_id: int) -> list[ConversationSummary]:
    return store.summaries(user_id)


def get_conversation(store: ConversationStore, user_id: int, conversation_id: str) -> Conversation:
    found = store.get(user_id, conversation_id)
    if found is None:
        raise LookupError("conversation not found")
    return found


def save_conversation(
    store: ConversationStore,
    user_id: int,
    conversation_id: str,
    title: str,
    messages: list[dict[str, Any]],
) -> Conversation:
    """Another user's id never reaches their row: every row is keyed by its owner too."""
    saved = Conversation(conversation_id, title, messages, utc_now())
    store.save(user_id, saved, KEPT_CONVERSATIONS)
    return saved


def delete_conversation(store: ConversationStore, user_id: int, conversation_id: str) -> None:
    if not store.delete(user_id, conversation_id):
        raise LookupError("conversation not found")
