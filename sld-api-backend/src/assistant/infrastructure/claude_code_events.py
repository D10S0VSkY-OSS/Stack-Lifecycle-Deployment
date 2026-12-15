# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Claude Code CLI's `stream-json` lines as assistant domain events.

Everything in these lines (text, tool input and results) is the model's or a tool's
output: untrusted data that is only passed on to the chat, never acted upon."""

from __future__ import annotations

import json
from collections.abc import Callable

from src.assistant.domain.model import (
    AssistantEvent,
    ModelUnavailableError,
    RunFailed,
    RunFinished,
    TextDelta,
    ToolFinished,
    ToolStarted,
    Usage,
)
from src.assistant.infrastructure.mcp_server import MCP_PREFIX, NO_TOOLS, SERVER, Wire, result_text

TOO_MANY_STEPS = "the assistant needed too many steps; ask a narrower question"
# Fixed texts on purpose: the route logs the error, and CLI output never reaches a log.
CLI_REFUSED = (
    "claude cli refused the request (credential refused, expired or rate limited, or no such model)"
)


def translate(line: Wire) -> list[AssistantEvent]:
    """One CLI line -> the events it carries; unknown types carry none."""
    handler = _HANDLERS.get(str(line.get("type")))
    return handler(line) if handler else []


def _system(line: Wire) -> list[AssistantEvent]:
    """An unreachable SLD MCP server would leave the assistant answering without data."""
    servers = line.get("mcp_servers") or []
    failed = any(
        isinstance(s, dict) and s.get("name") == SERVER and s.get("status") == "failed"
        for s in servers
    )
    return [RunFailed(NO_TOOLS)] if failed else []


def _assistant(line: Wire) -> list[AssistantEvent]:
    if line.get("error") or line.get("is_api_error_message"):
        raise ModelUnavailableError(CLI_REFUSED)
    return [event for block in _blocks(line) for event in _assistant_block(block)]


def _assistant_block(block: Wire) -> list[AssistantEvent]:
    if block.get("type") == "text" and block.get("text"):
        return [TextDelta(str(block["text"]))]
    if block.get("type") == "tool_use":
        name = str(block.get("name") or "").removeprefix(MCP_PREFIX)
        arguments = json.dumps(block.get("input") or {})
        return [ToolStarted(str(block.get("id") or ""), name, arguments)]
    return []


def _user(line: Wire) -> list[AssistantEvent]:
    """Tool results come back to the model as a user message."""
    return [
        ToolFinished(
            str(block.get("tool_use_id") or ""),
            result_text(block.get("content")),
            bool(block.get("is_error")),
        )
        for block in _blocks(line)
        if block.get("type") == "tool_result"
    ]


def _result(line: Wire) -> list[AssistantEvent]:
    if line.get("subtype") == "error_max_turns":
        return [RunFailed(TOO_MANY_STEPS)]
    if line.get("is_error") or line.get("subtype") != "success":
        raise ModelUnavailableError(CLI_REFUSED)
    return [RunFinished(_usage(line.get("usage") or {}))]


def _usage(usage: Wire) -> Usage:
    read = sum(
        int(usage.get(key) or 0)
        for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    )
    return Usage(read, int(usage.get("output_tokens") or 0))


def _blocks(line: Wire) -> list[Wire]:
    content = (line.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


_HANDLERS: dict[str, Callable[[Wire], list[AssistantEvent]]] = {
    "system": _system,
    "assistant": _assistant,
    "user": _user,
    "result": _result,
}
