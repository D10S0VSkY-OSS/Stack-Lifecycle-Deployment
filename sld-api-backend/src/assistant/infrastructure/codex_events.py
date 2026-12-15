# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""`codex exec --json` lines as assistant domain events (checked with codex-cli 0.177.4).

Like the Claude CLI's, everything in them is untrusted data for the chat alone."""

from __future__ import annotations

import json

from src.assistant.domain.model import (
    AssistantEvent,
    ModelUnavailableError,
    RunFinished,
    TextDelta,
    ToolFinished,
    ToolStarted,
    Usage,
    new_id,
)
from src.assistant.infrastructure.mcp_server import Wire, result_text

# A fixed text on purpose: the route logs the error, and the CLI's may echo the key.
CLI_REFUSED = (
    "codex cli failed the turn (credential refused, expired or rate limited, or no such model)"
)


class CodexTranslator:
    def __init__(self) -> None:
        self._run = new_id()  # items are numbered per run, and a chat holds many runs
        self._in_text = False

    def __call__(self, line: Wire) -> list[AssistantEvent]:
        kind = line.get("type")
        if kind == "turn.completed":
            usage = line.get("usage") or {}
            return [
                RunFinished(
                    Usage(int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))
                )
            ]
        if kind == "turn.failed":
            raise ModelUnavailableError(CLI_REFUSED)
        item = line.get("item") or {}
        if item.get("type") == "agent_message" and kind == "item.completed":
            return self._message(str(item.get("text") or ""))
        if item.get("type") == "mcp_tool_call":
            return self._tool(item, done=kind == "item.completed")
        return []

    def _message(self, text: str) -> list[AssistantEvent]:
        """Messages arrive whole; two in a row are two paragraphs."""
        if not text:
            return []
        gap, self._in_text = "\n\n" if self._in_text else "", True
        return [TextDelta(gap + text)]

    def _tool(self, item: Wire, done: bool) -> list[AssistantEvent]:
        self._in_text = False
        call_id = f"{self._run}-{item.get('id')}"
        if not done:
            arguments = json.dumps(item.get("arguments") or {})
            return [ToolStarted(call_id, str(item.get("tool") or ""), arguments)]
        error = (item.get("error") or {}).get("message")
        content = (item.get("result") or {}).get("content")
        return [
            ToolFinished(call_id, result_text(error or content), item.get("status") == "failed")
        ]
