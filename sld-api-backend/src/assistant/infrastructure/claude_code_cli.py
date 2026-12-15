# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Claude Code CLI: a Claude subscription, an Anthropic API key or a compatible gateway.

`claude -p` with no built-in tools, no user or project settings and only SLD's MCP server,
called with the turn's workspace pass."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from src.assistant.domain.connection import ConnectionKind, ModelConnection, ModelNotConnectedError
from src.assistant.domain.model import ModelUnavailableError, Question
from src.assistant.infrastructure.claude_code_events import translate
from src.assistant.infrastructure.cli_gateway import Launch, Translate, write_private
from src.assistant.infrastructure.mcp_server import SERVER
from src.assistant.infrastructure.turn_input import mcp_headers
from src.shared_kernel.domain.errors import ValidationFailedError

DEFAULT_MODEL = "sonnet"
SECRET_VARIABLE = {
    ConnectionKind.CLAUDE_SUBSCRIPTION: "CLAUDE_CODE_OAUTH_TOKEN",
    ConnectionKind.ANTHROPIC_API: "ANTHROPIC_API_KEY",
    ConnectionKind.ANTHROPIC_GATEWAY: "ANTHROPIC_AUTH_TOKEN",
}


class ClaudeCodeCli:
    def __init__(
        self, binary: str, mcp_url: str, max_turns: int, check_gateway: Callable[[str], None]
    ) -> None:
        self._binary = binary
        self._mcp_url = mcp_url
        self._max_turns = max_turns
        self._check_gateway = check_gateway

    @asynccontextmanager
    async def turn(self, root: Path, question: Question, system: str) -> AsyncGenerator[Launch]:
        connection = question.connection
        if connection is None:
            raise ModelNotConnectedError
        if connection.base_url:
            try:
                await asyncio.to_thread(self._check_gateway, connection.base_url)
            except ValidationFailedError as error:
                raise ModelUnavailableError(error.message) from None
        config = {
            "mcpServers": {
                SERVER: {"type": "http", "url": self._mcp_url, "headers": mcp_headers(question)}
            }
        }
        path = write_private(root / "mcp.json", json.dumps(config))
        model = connection.model or DEFAULT_MODEL
        yield Launch(
            command(self._binary, path, system, self._max_turns, model), child_env(connection)
        )

    def translator(self) -> Translate:
        return translate


def command(binary: str, mcp_config: Path, system: str, max_turns: int, model: str) -> list[str]:
    """No built-in tools, no settings sources, only SLD's MCP tools, never a prompt."""
    return [
        binary,
        "-p",
        "--output-format", "stream-json",
        "--verbose",
        "--strict-mcp-config",
        "--mcp-config", str(mcp_config),
        "--tools", "",
        "--allowedTools", f"mcp__{SERVER}",  # every tool of the `sld` server, nothing else
        "--permission-mode", "dontAsk",
        "--permission-prompts", "none",  # anything that would prompt is denied
        "--setting-sources", "",
        "--disable-slash-commands",
        "--no-session-persistence",
        "--system-prompt", system,
        "--max-turns", str(max_turns),
        "--model", model,
    ]  # fmt: skip


def child_env(connection: ModelConnection) -> dict[str, str]:
    env = {SECRET_VARIABLE[connection.kind]: connection.secret}
    return env | ({"ANTHROPIC_BASE_URL": connection.base_url} if connection.base_url else {})
