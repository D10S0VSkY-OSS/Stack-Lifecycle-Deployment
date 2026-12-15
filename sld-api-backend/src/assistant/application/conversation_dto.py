# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""API shapes of the assistant's chat history; the size caps are enforced here, at the edge."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from src.assistant.domain.conversations import Conversation, ConversationSummary

MAX_MESSAGES = 100
MAX_TEXT = 16_000
"""Characters of one message's text, one tool call's arguments or one tool result."""
MAX_TOTAL = 200_000
"""Characters of the whole conversation."""
MAX_TITLE = 120

Ref = Field(min_length=1, max_length=128)


class ToolCallIo(BaseModel):
    id: str = Ref
    name: str = Ref
    arguments: str = Field("", max_length=MAX_TEXT)


class MessageIo(BaseModel):
    """A chat line as the web draws it; no other role is kept."""

    id: str = Ref
    role: Literal["user", "assistant", "tool"]
    content: str = Field("", max_length=MAX_TEXT)
    tool_calls: list[ToolCallIo] = Field(default_factory=list, max_length=20)
    tool_call_id: str | None = Field(None, max_length=128)
    error: str | None = Field(None, max_length=2_000)

    def size(self) -> int:
        return len(self.content) + sum(len(call.arguments) for call in self.tool_calls)


class ConversationIn(BaseModel):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    messages: list[MessageIo] = Field(min_length=1, max_length=MAX_MESSAGES)

    @model_validator(mode="after")
    def _within_total(self) -> Self:
        if sum(message.size() for message in self.messages) > MAX_TOTAL:
            raise ValueError(f"a conversation holds at most {MAX_TOTAL} characters")
        return self

    def stored_messages(self) -> list[dict[str, object]]:
        return [message.model_dump(exclude_none=True) for message in self.messages]


class ConversationSummaryOut(BaseModel):
    id: str
    title: str
    updated_at: datetime

    @classmethod
    def of(cls, summary: ConversationSummary | Conversation) -> ConversationSummaryOut:
        return cls(id=summary.id, title=summary.title, updated_at=summary.updated_at)


class ConversationOut(ConversationSummaryOut):
    messages: list[MessageIo]

    @classmethod
    def full(cls, conversation: Conversation) -> ConversationOut:
        return cls(
            id=conversation.id,
            title=conversation.title,
            updated_at=conversation.updated_at,
            messages=[MessageIo.model_validate(m) for m in conversation.messages],
        )
