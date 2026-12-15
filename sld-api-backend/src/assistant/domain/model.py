# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a chat with the SLD assistant is made of: a question, a run and its events."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from src.assistant.domain.connection import ModelConnection

ASSISTANT_FAILED = "ASSISTANT_FAILED"
MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
MODEL_NOT_CONNECTED = "MODEL_NOT_CONNECTED"


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class TextDelta:
    text: str


@dataclass(frozen=True)
class ToolStarted:
    call_id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ToolFinished:
    call_id: str
    result: str
    failed: bool = False


@dataclass(frozen=True)
class RunFinished:
    usage: Usage = field(default_factory=Usage)


@dataclass(frozen=True)
class RunFailed:
    message: str
    code: str = ASSISTANT_FAILED


AssistantEvent = TextDelta | ToolStarted | ToolFinished | RunFinished | RunFailed


class ModelUnavailableError(Exception):
    """The LLM endpoint refused or failed (missing or expired key, no such model)."""


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class McpPass:
    """One turn's credentials to MCP: the workspace's and the asking user's."""

    authorization: str
    delegation: str
    workspace: str = ""  # slug, told to the model: every tool answers for it alone
    # What this workspace calls a project (singular, plural); tools still say project/squad.
    project_term: tuple[str, str] = ("proyecto", "proyectos")
    term_key: str = "project"  # a preset's key, or "custom" for the owner's own words
    locale: str = "es"  # the person's UI language: the model answers in it


@dataclass(frozen=True)
class Question:
    """The person's last message, the conversation before it and its thread."""

    text: str
    history: tuple[ChatMessage, ...]
    thread_id: str
    run_id: str = ""
    mcp: McpPass | None = None
    connection: ModelConnection | None = None  # the asker's own


@dataclass(frozen=True)
class Asker:
    """Who asks: their user id and the squads they can see (admins see all)."""

    user_id: int
    squads: frozenset[str]
    sees_all: bool = False

    def session_for(self, thread_id: str) -> str:
        """Agent sessions are per user: two users never share one thread."""
        return f"u{self.user_id}-{thread_id}"


def utc_now() -> datetime:
    """Naive UTC, like the rest of SLD's DateTime columns."""
    return datetime.now(UTC).replace(tzinfo=None)


def new_id() -> str:
    return uuid.uuid4().hex
