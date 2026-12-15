# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Codex CLI: a ChatGPT subscription or an OpenAI API key.

`codex exec` in a CODEX_HOME of its own whose config leaves SLD's MCP server as the only
thing it can act with. shortcut: it has no limit of steps like Claude's --max-turns; the
gateway's deadline bounds a run."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager, AbstractContextManager, asynccontextmanager
from pathlib import Path

from src.assistant.domain.connection import (
    ConnectionKind,
    ConnectionStore,
    ModelConnection,
    ModelNotConnectedError,
)
from src.assistant.domain.model import Question, utc_now
from src.assistant.infrastructure.cli_gateway import Launch, Translate, write_private
from src.assistant.infrastructure.codex_events import CodexTranslator
from src.assistant.infrastructure.mcp_server import SERVER
from src.assistant.infrastructure.turn_input import mcp_headers

# Checked with codex-cli 0.177.4 against a fake Responses API. The model is still offered
# `apply_patch`, which has no environment to run in (see NO_ENVIRONMENT).
LOCKDOWN = """
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "disabled"
project_doc_max_bytes = 0
cli_auth_credentials_store = "file"
check_for_update_on_startup = false
include_permissions_instructions = false
include_environment_context = false
include_apps_instructions = false
include_collaboration_mode_instructions = false

[analytics]
enabled = false
[history]
persistence = "none"
[agents]
enabled = false
[skills]
include_instructions = false
[skills.bundled]
enabled = false
[tools.experimental_request_user_input]
enabled = false

[features]
shell_tool = false
unified_exec = false
shell_snapshot = false
view_image = false
image_generation = false
browser_use = false
computer_use = false
plugins = false
remote_plugin = false
apps = false
hooks = false
goals = false
sleep_tool = false
tool_suggest = false
skill_mcp_dependency_install = false
"""
NO_ENVIRONMENT = {"CODEX_EXEC_SERVER_URL": "none"}
"""No execution environment: a shell or file tool the model calls anyway is refused."""


class CodexCli:
    def __init__(
        self,
        binary: str,
        mcp_url: str,
        connections: Callable[[], AbstractContextManager[ConnectionStore]],
        one_at_a_time: Callable[[int], AbstractAsyncContextManager[None]],
    ) -> None:
        self._binary = binary
        self._mcp_url = mcp_url
        self._connections = connections
        self._one_at_a_time = one_at_a_time

    @asynccontextmanager
    async def turn(self, root: Path, question: Question, system: str) -> AsyncGenerator[Launch]:
        connection = question.connection
        if connection is None:
            raise ModelNotConnectedError
        home = root / "codex"
        home.mkdir(mode=0o700)
        instructions = write_private(home / "instructions.md", system)
        config = codex_config(connection.model, instructions, self._mcp_url, mcp_headers(question))
        write_private(home / "config.toml", config)
        launch = Launch(command(self._binary), {"CODEX_HOME": str(home)} | NO_ENVIRONMENT)
        if connection.kind is ConnectionKind.OPENAI_API:
            launch.env["CODEX_API_KEY"] = connection.secret
            yield launch
            return
        async with self._session(home / "auth.json", connection):
            yield launch

    @asynccontextmanager
    async def _session(self, path: Path, asked: ModelConnection) -> AsyncGenerator[None]:
        """The CLI renews the sign-in by spending its refresh token and rewriting the file:
        one turn at a time, from the file saved by the previous one, and saved back even
        when the turn fails or is stopped."""
        async with self._one_at_a_time(asked.user_id):
            with self._connections() as store:
                current = store.get(asked.user_id)
            if current is None or current.kind is not asked.kind:  # changed while it waited
                raise ModelNotConnectedError
            write_private(path, current.secret)
            try:
                yield
            finally:
                left = path.read_text(errors="replace") if path.exists() else ""
                fresh = current.renewed(left, utc_now())
                if fresh:
                    with self._connections() as store:
                        store.swap(current, fresh)

    def translator(self) -> Translate:
        return CodexTranslator()


def command(binary: str) -> list[str]:
    """`--strict-config`: a version that renames one of the switches above fails to start
    instead of silently giving the model a tool back. The prompt comes by stdin."""
    return [
        binary,
        "exec",
        "--json",
        "--strict-config",
        "--ephemeral",
        "--skip-git-repo-check",
        "-",
    ]


def codex_config(model: str | None, instructions: Path, url: str, headers: dict[str, str]) -> str:
    """Top-level keys first, as TOML needs. MCP tools are approved up front: with no one to
    ask, Codex refuses any tool not marked read-only, and SLD's server only reads."""
    top = {"model_instructions_file": str(instructions)} | ({"model": model} if model else {})
    server = {"url": url, "required": True, "default_tools_approval_mode": "approve"}
    return "\n".join(
        [
            *_toml(top),
            LOCKDOWN,
            f"[mcp_servers.{SERVER}]",
            *_toml(server),
            f"[mcp_servers.{SERVER}.http_headers]",
            *_toml(headers),
            "",
        ]
    )


def _toml(values: dict[str, str | bool]) -> list[str]:
    """Strings and booleans are written alike in JSON and TOML."""
    return [f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in values.items()]
