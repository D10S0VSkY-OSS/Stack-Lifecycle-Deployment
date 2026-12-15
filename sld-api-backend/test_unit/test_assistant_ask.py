# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The ask use case and the AG-UI endpoint, with a fake agent gateway."""

import asyncio
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.assistant.application.ask import LiveRuns, ask, stop
from src.assistant.domain.connection import (
    ConnectionKind,
    ModelConnection,
    ModelNotConnectedError,
)
from src.assistant.domain.model import (
    Asker,
    McpPass,
    Question,
    RunFailed,
    RunFinished,
    TextDelta,
    utc_now,
)
from src.assistant.infrastructure.http import chat_routes
from src.shared.security import deps


class FakeGateway:
    def __init__(self, events, hang=False):
        self._events, self._hang = events, hang
        self.started, self.stopped = [], []

    async def start(self, question, session_id):
        self.started.append((question.text, session_id))
        return "agent-run"

    async def events(self, run_id):
        for event in self._events:
            yield event
        if self._hang:
            await asyncio.sleep(10)

    async def stop(self, run_id):
        self.stopped.append(run_id)


ASKER = Asker(7, frozenset({"red"}))
MINE = ModelConnection(7, ConnectionKind.ANTHROPIC_API, "sk-mine", None, None, utc_now())
QUESTION = Question("why?", (), "thread", "run-1", connection=MINE)


async def _all(gateway, live=None):
    return [e async for e in ask(gateway, live or LiveRuns(), ASKER, QUESTION)]


def test_ask_relays_events_in_a_per_user_session():
    gateway = FakeGateway([TextDelta("hi"), RunFinished()])
    assert asyncio.run(_all(gateway)) == [TextDelta("hi"), RunFinished()]
    assert gateway.started == [("why?", "u7-thread")] and gateway.stopped == []


@pytest.mark.parametrize("connection", [None, replace(MINE, user_id=8)])
def test_a_turn_runs_only_on_the_askers_own_connection(connection):
    gateway = FakeGateway([RunFinished()])

    async def run():
        question = replace(QUESTION, connection=connection)
        return [e async for e in ask(gateway, LiveRuns(), ASKER, question)]

    with pytest.raises(ModelNotConnectedError):
        asyncio.run(run())
    assert gateway.started == []


def test_a_stream_without_terminal_event_is_reported_cut():
    events = asyncio.run(_all(FakeGateway([TextDelta("hi")])))
    assert isinstance(events[-1], RunFailed)


def test_a_client_that_leaves_mid_run_stops_the_agent():
    gateway, live = FakeGateway([TextDelta("hi")], hang=True), LiveRuns()

    async def leave_early():
        stream = ask(gateway, live, ASKER, QUESTION)
        await stream.__anext__()
        assert live.agent_run(7, "run-1") == "agent-run"
        await stream.aclose()

    asyncio.run(leave_early())
    assert gateway.stopped == ["agent-run"] and live.runs == {}


def test_stop_only_finds_the_callers_own_run():
    gateway, live = FakeGateway([]), LiveRuns({(7, "run-1"): "agent-run"})
    with pytest.raises(LookupError):
        asyncio.run(stop(gateway, live, 8, "run-1"))
    asyncio.run(stop(gateway, live, 7, "run-1"))
    assert gateway.stopped == ["agent-run"]


TURN_PASS = McpPass(authorization="sldak_k.s", delegation="slddu.c.d")


def _client(monkeypatch, gateway, turn_pass=TURN_PASS, connection=MINE):
    app = FastAPI()
    app.include_router(chat_routes.router, prefix="/api/v1/assistant")
    user = SimpleNamespace(id=7, squad=["red"], role=["developer"])
    app.dependency_overrides[deps.get_current_active_user] = lambda: user
    app.dependency_overrides[deps.get_db] = lambda: SimpleNamespace(close=lambda: None, info={})
    app.dependency_overrides[chat_routes.gateway] = lambda: gateway
    monkeypatch.setattr(chat_routes, "asker_of", lambda db, u: Asker(7, frozenset({"red"})))
    monkeypatch.setattr(chat_routes, "mcp_pass", lambda db, u, browser=None: turn_pass)
    store = SimpleNamespace(get=lambda user_id: connection)
    monkeypatch.setattr(chat_routes, "SqlConnections", lambda db: store)
    return TestClient(app)


BODY = {
    "threadId": "t1", "runId": "r1", "state": {}, "tools": [], "context": [],
    "forwardedProps": {}, "messages": [{"id": "m1", "role": "user", "content": "why?"}],
}  # fmt: skip


def test_agui_endpoint_streams_sse(monkeypatch):
    gateway = FakeGateway([TextDelta("hi"), RunFinished()])
    client = _client(monkeypatch, gateway)
    response = client.post("/api/v1/assistant/agui", json=BODY)
    assert response.status_code == 200
    events = [
        json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")
    ]
    assert [e["type"] for e in events] == [
        "RUN_STARTED", "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END",
        "RUN_FINISHED",
    ]  # fmt: skip


def test_agui_endpoint_tells_a_person_without_a_model_to_connect_one(monkeypatch):
    client = _client(monkeypatch, FakeGateway([RunFinished()]), connection=None)
    text = client.post("/api/v1/assistant/agui", json=BODY).text
    last = json.loads(text.strip().splitlines()[-1][5:])
    assert last["type"] == "RUN_ERROR" and last["code"] == "MODEL_NOT_CONNECTED"


def test_agui_endpoint_refuses_a_turn_without_its_workspace_pass(monkeypatch):
    gateway = FakeGateway([RunFinished()])
    client = _client(monkeypatch, gateway, turn_pass=None)
    assert client.post("/api/v1/assistant/agui", json=BODY).status_code == 503
    assert gateway.started == []  # no runtime ever reads with a global key


def test_agui_endpoint_needs_a_question_last(monkeypatch):
    client = _client(monkeypatch, FakeGateway([]))
    body = BODY | {"messages": [{"id": "m1", "role": "assistant", "content": "hi"}]}
    assert client.post("/api/v1/assistant/agui", json=body).status_code == 422


def test_agui_endpoint_requires_authentication():
    app = FastAPI()
    app.include_router(chat_routes.router, prefix="/api/v1/assistant")
    app.dependency_overrides[deps.get_db] = lambda: SimpleNamespace(close=lambda: None)
    assert TestClient(app).post("/api/v1/assistant/agui", json=BODY).status_code == 401
