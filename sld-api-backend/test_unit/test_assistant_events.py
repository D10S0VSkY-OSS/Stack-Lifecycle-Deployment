# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Assistant events -> AG-UI events."""

from src.assistant.domain.model import (
    MODEL_UNAVAILABLE,
    RunFailed,
    RunFinished,
    TextDelta,
    ToolFinished,
    ToolStarted,
)
from src.assistant.infrastructure.http.agui import AguiTranslator


def test_agui_wraps_text_around_tool_calls():
    agui = AguiTranslator("t1", "r1")
    produced = [*agui.opening()]
    for event in (
        TextDelta("Looking"),
        ToolStarted("c1", "list_stacks", "not json"),
        ToolFinished("c1", '{"ok": 1}'),
        TextDelta("Done"),
        RunFinished(),
    ):
        produced += agui.translate(event)
    kinds = [e.type.value for e in produced]
    assert kinds == [
        "RUN_STARTED", "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END",
        "TOOL_CALL_START", "TOOL_CALL_ARGS", "TOOL_CALL_END", "TOOL_CALL_RESULT",
        "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "RUN_FINISHED",
    ]  # fmt: skip
    assert produced[5].delta == '{"preview": "not json"}'


def test_agui_failure_closes_open_text():
    agui = AguiTranslator("t1", "r1")
    agui.translate(TextDelta("partial"))
    closing, error = agui.translate(RunFailed("boom", MODEL_UNAVAILABLE))
    assert closing.type.value == "TEXT_MESSAGE_END"
    assert error.type.value == "RUN_ERROR" and error.code == MODEL_UNAVAILABLE
