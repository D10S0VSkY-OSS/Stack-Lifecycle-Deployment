# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Codex CLI: its JSONL (recorded from codex-cli 0.177.4), its config and the
ChatGPT session it renews."""

import asyncio
import json
import stat
import sys
import tomllib
from contextlib import asynccontextmanager, nullcontext

import pytest

from src.assistant.domain.connection import (
    ConnectionKind,
    ModelConnection,
    ModelNotConnectedError,
)
from src.assistant.domain.model import (
    McpPass,
    ModelUnavailableError,
    Question,
    RunFailed,
    RunFinished,
    TextDelta,
    ToolFinished,
    ToolStarted,
    Usage,
    utc_now,
)
from src.assistant.infrastructure.cli_gateway import CliGateway
from src.assistant.infrastructure.codex_cli import CodexCli
from src.assistant.infrastructure.codex_events import CodexTranslator

TOOL = {"id": "item_1", "type": "mcp_tool_call", "server": "sld", "tool": "list_stacks",
        "arguments": {"q": "a"}}  # fmt: skip
RECORDED = [
    {"type": "thread.started", "thread_id": "01a27ae8"},
    {"type": "turn.started"},
    {"type": "error", "message": "Reconnecting... 2/5 (stream disconnected)"},
    {"type": "item.completed",
     "item": {"id": "item_0", "type": "agent_message", "text": "Let me look."}},
    {"type": "item.started",
     "item": TOOL | {"result": None, "error": None, "status": "in_progress"}},
    {"type": "item.completed", "item": TOOL | {
        "result": {"content": [{"type": "text", "text": '{"stacks":3}'}]},
        "error": None, "status": "completed"}},
    {"type": "item.completed",
     "item": {"id": "item_2", "type": "agent_message", "text": "You have 3 stacks."}},
    {"type": "turn.completed", "usage": {
        "input_tokens": 22, "cached_input_tokens": 2, "output_tokens": 6}},
]  # fmt: skip


def _translate(lines):
    translate = CodexTranslator()
    return [event for line in lines for event in translate(line)]


def test_recorded_lines_become_the_chat_events():
    first, started, finished, last, done = _translate(RECORDED)
    assert first == TextDelta("Let me look.") and last == TextDelta("You have 3 stacks.")
    assert started == ToolStarted(started.call_id, "list_stacks", '{"q": "a"}')
    assert finished == ToolFinished(started.call_id, '{"stacks":3}')
    assert done == RunFinished(Usage(22, 6))


def test_call_ids_differ_between_runs_of_one_chat():
    assert _translate(RECORDED)[1].call_id != _translate(RECORDED)[1].call_id


def test_two_messages_in_a_row_are_two_paragraphs():
    assert [e.text for e in _translate([RECORDED[3], RECORDED[6]])] == [
        "Let me look.",
        "\n\nYou have 3 stacks.",
    ]


def test_a_failed_tool_and_a_failed_turn():
    refused = TOOL | {"result": None, "error": {"message": "no"}, "status": "failed"}
    (failed,) = _translate([{"type": "item.completed", "item": refused}])
    assert failed.failed and failed.result == "no"
    with pytest.raises(ModelUnavailableError) as error:
        _translate([{"type": "turn.failed", "error": {"message": "401: bad key sk-leak"}}])
    assert "sk-leak" not in str(error.value)


def _session(refresh_token, last_refresh):
    tokens = {"id_token": "i", "access_token": "a", "refresh_token": refresh_token}
    return json.dumps(
        {"auth_mode": "chatgpt", "tokens": tokens, "last_refresh": last_refresh},
        separators=(",", ":"),
    )


OLD = _session("rt-old", "2026-12-01T00:00:00Z")
NEW = _session("rt-new", "2026-12-15T18:17:10.754822801Z")


class MemoryStore:
    def __init__(self, connection):
        self.connection = connection

    def get(self, user_id):
        return self.connection

    def swap(self, used, fresh):
        if self.connection != used:
            return False
        self.connection = fresh
        return True


def _connection(kind=ConnectionKind.CODEX_SUBSCRIPTION, secret=OLD, model=None):
    return ModelConnection(1, kind, secret, model, None, utc_now())


@asynccontextmanager
async def _free(_user_id):
    yield


def _question(connection):
    return Question("why?", (), "t", mcp=McpPass("sldak_k.s", "slddu.x.y"), connection=connection)


def _cli(store, binary="codex", lock=_free):
    return CodexCli(binary, "http://sld-mcp:9009/mcp", lambda: nullcontext(store), lock)


async def _prepared(tmp_path, connection):
    """(argv, env, parsed config, whether there is an auth.json) while the turn is live."""
    cli = _cli(MemoryStore(connection))
    async with cli.turn(tmp_path, _question(connection), "persona") as launch:
        home = tmp_path / "codex"
        files = {f.name: f.read_text() for f in home.iterdir()}
        assert {stat.S_IMODE(f.stat().st_mode) for f in home.iterdir()} == {0o600}
        return launch, tomllib.loads(files["config.toml"]), files


def test_sld_mcp_is_the_only_thing_codex_can_act_with(tmp_path):
    launch, config, files = asyncio.run(_prepared(tmp_path, _connection()))
    assert list(config["mcp_servers"]) == ["sld"]
    headers = config["mcp_servers"]["sld"]["http_headers"]
    assert headers == {"Authorization": "Bearer sldak_k.s", "X-SLD-User": "slddu.x.y"}
    assert not any(config["features"].values()) and config["web_search"] == "disabled"
    assert (config["approval_policy"], config["sandbox_mode"]) == ("never", "read-only")
    assert launch.env["CODEX_EXEC_SERVER_URL"] == "none" and "--strict-config" in launch.argv
    assert files["instructions.md"] == "persona" and files["auth.json"] == OLD
    assert "model" not in config and "CODEX_API_KEY" not in launch.env


def test_an_api_key_travels_in_the_environment_alone(tmp_path):
    connection = _connection(ConnectionKind.OPENAI_API, "sk-mine", "gpt-5.5")
    launch, config, files = asyncio.run(_prepared(tmp_path, connection))
    assert launch.env["CODEX_API_KEY"] == "sk-mine" and config["model"] == "gpt-5.5"
    assert "sk-mine" not in " ".join([*launch.argv, *files.values()]) + repr(launch)


def _fake_codex(tmp_path, leaves, then="", lines=RECORDED):
    script = tmp_path / "codex"
    text = "\n".join(json.dumps(line) for line in lines)
    script.write_text(
        f"#!{sys.executable}\nimport os, sys, time\nsys.stdin.read()\n"
        f"open(os.environ['CODEX_HOME'] + '/auth.json', 'w').write({leaves!r})\n"
        f"print({text!r}, flush=True)\n{then}\n"
    )
    script.chmod(0o755)
    (tmp_path / "SOUL.md").write_text("You are the SLD assistant.")
    return str(script)


async def _run(tmp_path, store, binary, stop_after=None, leave_after=None):
    clis = {ConnectionKind.CODEX_SUBSCRIPTION: _cli(store, binary)}
    gateway = CliGateway(clis, tmp_path, 5.0)
    run_id = await gateway.start(_question(store.connection), "s")
    found, events = [], gateway.events(run_id)
    async for event in events:
        found.append(event)
        if len(found) == stop_after:
            await gateway.stop(run_id)
        if len(found) == leave_after:
            await events.aclose()
    return found


def test_the_renewed_session_is_saved_for_the_next_turn(tmp_path):
    store = MemoryStore(_connection())
    found = asyncio.run(_run(tmp_path, store, _fake_codex(tmp_path, NEW)))
    assert isinstance(found[-1], RunFinished) and store.connection.secret == NEW


@pytest.mark.parametrize("how", ["stop_after", "leave_after"])
def test_the_renewed_session_survives_a_cut_turn(tmp_path, how):
    store = MemoryStore(_connection())
    binary = _fake_codex(tmp_path, NEW, "time.sleep(30)", RECORDED[:4])
    found = asyncio.run(_run(tmp_path, store, binary, **{how: 1}))
    assert store.connection.secret == NEW
    assert (found[-1] == RunFailed("the run was stopped")) is (how == "stop_after")


@pytest.mark.parametrize("left", ["", "{half", _session("rt-spent", "2026-11-01T00:00:00Z")])
def test_a_broken_or_older_file_never_replaces_the_saved_one(tmp_path, left):
    store = MemoryStore(_connection())
    asyncio.run(_run(tmp_path, store, _fake_codex(tmp_path, left)))
    assert store.connection.secret == OLD


def test_a_waiting_turn_starts_from_what_the_previous_one_saved(tmp_path):
    asked = _connection()
    store = MemoryStore(asked)

    @asynccontextmanager
    async def lock(_user_id):
        store.connection = _connection(secret=NEW)  # the turn ahead renewed it
        yield

    async def run():
        async with _cli(store, lock=lock).turn(tmp_path, _question(asked), "p"):
            return (tmp_path / "codex" / "auth.json").read_text()

    assert asyncio.run(run()) == NEW


def test_a_connection_deleted_while_waiting_is_not_used(tmp_path):
    async def run():
        async with _cli(MemoryStore(None)).turn(tmp_path, _question(_connection()), "p"):
            pass

    with pytest.raises(ModelNotConnectedError):
        asyncio.run(run())
