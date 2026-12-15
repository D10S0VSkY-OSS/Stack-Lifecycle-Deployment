# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the assistant needs from the outside world. Implementations live in infrastructure."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Protocol

from src.assistant.domain.model import AssistantEvent, Question


class AssistantGateway(Protocol):
    """The agent's run API: start a run, read its events, stop it."""

    async def start(self, question: Question, session_id: str) -> str: ...

    def events(self, run_id: str) -> AsyncGenerator[AssistantEvent]: ...

    async def stop(self, run_id: str) -> None: ...
