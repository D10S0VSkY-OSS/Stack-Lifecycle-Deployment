# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HTTP edge of the chat history: each user reads and writes only their own."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy.orm import Session

from src.assistant.application import conversations
from src.assistant.application.conversation_dto import (
    ConversationIn,
    ConversationOut,
    ConversationSummaryOut,
)
from src.assistant.infrastructure.sql_conversations import SqlConversations
from src.shared.security import deps

router = APIRouter()
ConversationId = Annotated[str, Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
NOT_FOUND = HTTPException(status_code=404, detail="Conversation not found")


@router.get("/conversations", summary="Your assistant conversations, newest first")
def list_conversations(
    current_user=Depends(deps.get_current_active_user), db: Session = Depends(deps.get_db)
) -> list[ConversationSummaryOut]:
    found = conversations.list_conversations(SqlConversations(db), int(current_user.id))
    return [ConversationSummaryOut.of(item) for item in found]


@router.get("/conversations/{conversation_id}", summary="One of your conversations")
def get_conversation(
    conversation_id: ConversationId,
    current_user=Depends(deps.get_current_active_user),
    db: Session = Depends(deps.get_db),
) -> ConversationOut:
    try:
        found = conversations.get_conversation(
            SqlConversations(db), int(current_user.id), conversation_id
        )
    except LookupError:
        raise NOT_FOUND from None
    return ConversationOut.full(found)


@router.put("/conversations/{conversation_id}", summary="Save one of your conversations")
def save_conversation(
    conversation_id: ConversationId,
    data: ConversationIn,
    current_user=Depends(deps.get_current_active_user),
    db: Session = Depends(deps.get_db),
) -> ConversationSummaryOut:
    saved = conversations.save_conversation(
        SqlConversations(db),
        int(current_user.id),
        conversation_id,
        data.title,
        data.stored_messages(),
    )
    return ConversationSummaryOut.of(saved)


@router.delete(
    "/conversations/{conversation_id}", status_code=204, summary="Delete one of your conversations"
)
def delete_conversation(
    conversation_id: ConversationId,
    current_user=Depends(deps.get_current_active_user),
    db: Session = Depends(deps.get_db),
) -> Response:
    try:
        conversations.delete_conversation(
            SqlConversations(db), int(current_user.id), conversation_id
        )
    except LookupError:
        raise NOT_FOUND from None
    return Response(status_code=204)
