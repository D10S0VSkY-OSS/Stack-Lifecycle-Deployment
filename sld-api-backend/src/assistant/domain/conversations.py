# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Each user's past chats with the assistant: private to them, the newest few kept."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

KEPT_CONVERSATIONS = 7
"""Saving one more deletes the least recently updated."""


@dataclass(frozen=True)
class ConversationSummary:
    id: str
    title: str
    updated_at: datetime


@dataclass(frozen=True)
class Conversation:
    id: str
    title: str
    messages: list[dict[str, Any]]
    """Only what the chat shows: texts and the tool cards it redraws."""
    updated_at: datetime


class ConversationStore(Protocol):
    """Every call is scoped to one user; nobody reads another's."""

    def summaries(self, user_id: int) -> list[ConversationSummary]:
        """Newest first."""
        ...

    def get(self, user_id: int, conversation_id: str) -> Conversation | None: ...

    def save(self, user_id: int, conversation: Conversation, keep: int) -> None:
        """Creates or replaces it, then deletes all but the `keep` most recent."""
        ...

    def delete(self, user_id: int, conversation_id: str) -> bool: ...
