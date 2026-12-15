# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The Claude Code CLI: stream-json -> AG-UI, its argv and env, and runs of a fake CLI."""

import asyncio
import json
import stat
import sys

import pytest

from src.assistant.domain.connection import ConnectionKind, ModelConnection
from src.assistant.domain.model import (
    ChatMessage,
    McpPass,
    ModelUnavailableError,
    Question,
    RunFailed,
    RunFinished,
    TextDelta,
    utc_now,
)
from src.assistant.infrastructure import claude_code_cli as cc
from src.assistant.infrastructure import turn_input
from src.assistant.infrastructure.claude_code_events import translate
from src.assistant.infrastructure.cli_gateway import CliGateway
from src.assistant.infrastructure.http.agui import AguiTranslator
from src.shared_kernel.domain.errors import ValidationFailedError

CHART = {"spec": {"kind": "bar", "metric": "deployments"}, "table": {"rows": [["prod", 3]]}}
FIXTURE = [
    {"type": "system", "subtype": "init", "mcp_servers": [{"name": "sld", "status": "connected"}]},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "Let me look."}]}},
    {"type": "assistant", "message": {"content": [{
        "type": "tool_use", "id": "toolu_1", "name": "mcp__sld__ui_propose_chart",
        "input": {"spec": CHART["spec"]},
    }]}},
    {"type": "user", "message": {"content": [{
        "type": "tool_result", "tool_use_id": "toolu_1",
        "content": [{"type": "text", "text": json.dumps(CHART)}],
    }]}},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "Here it is."}]}},
    {"type": "result", "subtype": "success", "usage": {"input_tokens": 5, "output_tokens": 2}},
]  # fmt: skip


def _connection(kind=ConnectionKind.CLAUDE_SUBSCRIPTION, model=None, base_url=None):
    return ModelConnection(1, kind, "tok-secret", model, base_url, utc_now())


def _agui(events):
    translator = AguiTranslator("t1", "r1")
    return [e.model_dump(by_alias=True) for ev in events for e in translator.translate(ev)]


def test_stream_json_comes_out_as_ag_ui_events():
    events = [event for line in FIXTURE for event in translate(line)]
    agui = _agui(events)
    assert [e["type"] for e in agui] == [
        "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END",
        "TOOL_CALL_START", "TOOL_CALL_ARGS", "TOOL_CALL_END", "TOOL_CALL_RESULT",
        "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "RUN_FINISHED",
    ]  # fmt: skip
    start, result = agui[3], agui[6]
    assert start["toolCallName"] == "ui_propose_chart"
    assert result["toolCallId"] == "toolu_1" and json.loads(result["content"]) == CHART


def test_unreachable_mcp_and_too_many_turns_fail_in_band():
    failed = {"type": "system", "mcp_servers": [{"name": "sld", "status": "failed"}]}
    assert isinstance(translate(failed)[0], RunFailed)
    assert isinstance(translate({"type": "result", "subtype": "error_max_turns"})[0], RunFailed)
    assert translate({"type": "rate_limit_event"}) == []


def test_refused_requests_are_model_unavailable():
    with pytest.raises(ModelUnavailableError):
        translate({"type": "assistant", "error": "authentication_failed", "message": {}})
    with pytest.raises(ModelUnavailableError):
        translate({"type": "result", "subtype": "success", "is_error": True})


async def _launch(tmp_path, connection, check=lambda url: None):
    question = Question("q", (), "t", mcp=McpPass("sld_agentkey", "d"), connection=connection)
    cli = cc.ClaudeCodeCli("claude", "http://sld-mcp:9009/mcp", 7, check)
    async with cli.turn(tmp_path, question, "persona") as launch:
        return launch


def test_argv_allows_only_sld_tools_and_never_carries_secrets(tmp_path):
    argv = asyncio.run(_launch(tmp_path, _connection())).argv
    assert argv[argv.index("--allowedTools") + 1] == "mcp__sld"
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--setting-sources") + 1] == ""
    assert argv[argv.index("--permission-prompts") + 1] == "none"
    assert argv[argv.index("--model") + 1] == "sonnet" and "--strict-mcp-config" in argv
    assert not any("tok-secret" in a or "sld_agentkey" in a for a in argv)


@pytest.mark.parametrize(
    ("connection", "env"),
    [
        (_connection(), {"CLAUDE_CODE_OAUTH_TOKEN": "tok-secret"}),
        (_connection(ConnectionKind.ANTHROPIC_API), {"ANTHROPIC_API_KEY": "tok-secret"}),
        (
            _connection(ConnectionKind.ANTHROPIC_GATEWAY, "m", "https://llm.example.com"),
            {
                "ANTHROPIC_AUTH_TOKEN": "tok-secret",
                "ANTHROPIC_BASE_URL": "https://llm.example.com",
            },
        ),
    ],
)
def test_each_kind_reaches_the_cli_by_its_own_variable(tmp_path, connection, env):
    launch = asyncio.run(_launch(tmp_path, connection))
    assert launch.env == env and "tok-secret" not in repr(launch)


def test_a_gateway_is_checked_again_before_the_turn(tmp_path):
    def refuse(url):
        raise ValidationFailedError("now it resolves inside")

    connection = _connection(ConnectionKind.ANTHROPIC_GATEWAY, "m", "https://llm.example.com")
    with pytest.raises(ModelUnavailableError):
        asyncio.run(_launch(tmp_path, connection, refuse))


def test_mcp_config_holds_the_turn_pass_owner_only(tmp_path):
    asyncio.run(_launch(tmp_path, _connection()))
    path = tmp_path / "mcp.json"
    server = json.loads(path.read_text())["mcpServers"]["sld"]
    assert server["headers"] == {"Authorization": "Bearer sld_agentkey", "X-SLD-User": "d"}
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_history_travels_in_the_prompt():
    question = Question(
        "and now?", (ChatMessage("user", "hi"), ChatMessage("assistant", "yo")), "t"
    )
    text = turn_input.prompt(question)
    assert "[user]\nhi" in text and text.endswith("and now?")


def _fake_cli(tmp_path, body, timeout=5.0):
    """A stand-in `claude`: Python reading the prompt and printing stream-json lines."""
    script = tmp_path / "claude"
    script.write_text(f"#!{sys.executable}\nimport json, sys, time\nsys.stdin.read()\n{body}\n")
    script.chmod(0o755)
    (tmp_path / "persona").mkdir()
    (tmp_path / "persona" / "SOUL.md").write_text("You are the SLD assistant.")
    cli = cc.ClaudeCodeCli(str(script), "http://x/mcp", 3, lambda url: None)
    clis = {ConnectionKind.CLAUDE_SUBSCRIPTION: cli}
    return CliGateway(clis, tmp_path / "persona", timeout)


async def _run(gateway, stop_after=None):
    mcp = McpPass("sldak_k.s", "slddu.x.y")
    question = Question("why?", (), "t", mcp=mcp, connection=_connection())
    run_id = await gateway.start(question, "u1-t")
    found = []
    async for event in gateway.events(run_id):
        found.append(event)
        if stop_after and len(found) == stop_after:
            await gateway.stop(run_id)
    return found


def test_a_fake_cli_run_relays_its_events(tmp_path):
    lines = json.dumps([json.dumps(line) for line in FIXTURE])
    gateway = _fake_cli(tmp_path, f"print('\\n'.join(json.loads({lines!r})))")
    found = asyncio.run(_run(gateway))
    assert found[0] == TextDelta("Let me look.") and isinstance(found[-1], RunFinished)


def test_a_stopped_run_ends_in_band(tmp_path):
    text = json.dumps(FIXTURE[1])
    body = f"print({text!r}, flush=True)\ntime.sleep(30)"
    gateway = _fake_cli(tmp_path, body)
    found = asyncio.run(_run(gateway, stop_after=1))
    assert found == [TextDelta("Let me look."), RunFailed("the run was stopped")]


def test_the_cli_sees_nothing_of_the_api_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("SLD_SECRET_VAULT", "vault")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "aws")
    body = """import os
names = " ".join(sorted(os.environ))
text = {"type": "assistant", "message": {"content": [{"type": "text", "text": names}]}}
print(json.dumps(text))
print(json.dumps({"type": "result", "subtype": "success"}))"""
    names = set(asyncio.run(_run(_fake_cli(tmp_path, body)))[0].text.split())
    assert names - {"LC_CTYPE"} == {"PATH", "HOME", "TMPDIR", "CLAUDE_CODE_OAUTH_TOKEN"}


def test_a_silent_cli_is_cut_at_the_deadline(tmp_path):
    with pytest.raises(ModelUnavailableError, match="timed out"):
        asyncio.run(_run(_fake_cli(tmp_path, "time.sleep(30)", timeout=0.3)))


def test_a_turn_without_its_workspace_pass_never_reaches_mcp():
    with pytest.raises(ModelUnavailableError):
        turn_input.mcp_headers(Question("q", (), "t"))
    headers = turn_input.mcp_headers(Question("q", (), "t", mcp=McpPass("sldak_k.s", "slddu.x.y")))
    assert headers == {"Authorization": "Bearer sldak_k.s", "X-SLD-User": "slddu.x.y"}


def test_the_model_is_told_its_workspace_and_nothing_without_a_pass():
    told = turn_input.workspace_note(Question("q", (), "t", mcp=McpPass("k", "d", "demo-mt")))
    assert "`demo-mt`" in told and "never filter by its name" in told
    assert turn_input.workspace_note(Question("q", (), "t")) == ""


def test_the_model_is_told_what_the_workspace_calls_its_projects():
    default = turn_input.workspace_note(Question("q", (), "t", mcp=McpPass("k", "d", "acme")))
    assert "«proyecto» (plural «proyectos»)" in default
    named = McpPass("k", "d", "acme", project_term=("aplicación", "aplicaciones"))
    told = turn_input.workspace_note(Question("q", (), "t", mcp=named))
    assert "«aplicación» (plural «aplicaciones»)" in told and "«proyecto»" not in told


def test_the_pass_reads_the_term_from_the_workspace_row():
    from types import SimpleNamespace

    from src.assistant.infrastructure.mcp_pass import _words

    custom = SimpleNamespace(
        project_term="custom",
        project_term_singular="cuenta",
        project_term_plural="cuentas",
        project_term_gender="f",
    )
    assert _words(custom) == ("cuenta", "cuentas")
    assert _words(None) == ("proyecto", "proyectos")


def test_the_model_answers_in_the_persons_language():
    spanish = turn_input.workspace_note(Question("q", (), "t", mcp=McpPass("k", "d", "acme")))
    assert "Always answer in Spanish (Spain)" in spanish
    german = McpPass("k", "d", "acme", ("aplicación", "aplicaciones"), "application", "de")
    told = turn_input.workspace_note(Question("q", (), "t", mcp=german))
    assert "Always answer in German" in told
    assert "`application` preset" in told and "usual German word" in told
    custom = McpPass("k", "d", "acme", ("célula", "células"), "custom", "fr")
    told = turn_input.workspace_note(Question("q", (), "t", mcp=custom))
    assert "«célula» (plural «células»)" in told and "Always answer in French" in told
