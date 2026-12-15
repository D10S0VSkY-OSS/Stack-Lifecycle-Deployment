# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Assistant domain events as AG-UI 1.0 events (one assistant message per text stretch)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from ag_ui.core import (
    BaseEvent,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)

from src.assistant.domain.model import (
    AssistantEvent,
    RunFailed,
    RunFinished,
    TextDelta,
    ToolFinished,
    ToolStarted,
    new_id,
)


class AguiTranslator:
    def __init__(self, thread_id: str, run_id: str) -> None:
        self._thread_id = thread_id
        self._run_id = run_id
        self._message_id: str | None = None
        self._handlers: dict[type, Callable[[Any], list[BaseEvent]]] = {
            TextDelta: self._text,
            ToolStarted: self._tool_started,
            ToolFinished: self._tool_finished,
            RunFinished: self._finished,
            RunFailed: self._failed,
        }

    def opening(self) -> list[BaseEvent]:
        return [RunStartedEvent(thread_id=self._thread_id, run_id=self._run_id)]

    def translate(self, event: AssistantEvent) -> list[BaseEvent]:
        return self._handlers[type(event)](event)

    def _close_text(self) -> list[BaseEvent]:
        if self._message_id is None:
            return []
        closing = TextMessageEndEvent(message_id=self._message_id)
        self._message_id = None
        return [closing]

    def _text(self, event: TextDelta) -> list[BaseEvent]:
        opening: list[BaseEvent] = []
        if self._message_id is None:
            self._message_id = new_id()
            opening = [TextMessageStartEvent(message_id=self._message_id, role="assistant")]
        return [*opening, TextMessageContentEvent(message_id=self._message_id, delta=event.text)]

    def _tool_started(self, event: ToolStarted) -> list[BaseEvent]:
        start = ToolCallStartEvent(tool_call_id=event.call_id, tool_call_name=event.name)
        args = [ToolCallArgsEvent(tool_call_id=event.call_id, delta=_json_args(event.arguments))]
        end = ToolCallEndEvent(tool_call_id=event.call_id)
        return [*self._close_text(), start, *(args if event.arguments else []), end]

    def _tool_finished(self, event: ToolFinished) -> list[BaseEvent]:
        result = ToolCallResultEvent(
            message_id=new_id(), tool_call_id=event.call_id, content=event.result, role="tool"
        )
        return [result]

    def _finished(self, _event: RunFinished) -> list[BaseEvent]:
        done = RunFinishedEvent(thread_id=self._thread_id, run_id=self._run_id)
        return [*self._close_text(), done]

    def _failed(self, event: RunFailed) -> list[BaseEvent]:
        return [*self._close_text(), RunErrorEvent(message=event.message, code=event.code)]


def _json_args(arguments: str) -> str:
    """AG-UI arguments are JSON; the runtime may only give a text preview of them."""
    try:
        json.loads(arguments)
    except ValueError:
        return json.dumps({"preview": arguments})
    return arguments
