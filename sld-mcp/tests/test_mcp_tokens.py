# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A personal MCP token is traded at the API; its holder's delegation is the only one used."""

import asyncio

import httpx
from test_tenant_scope import delegation  # sets the env server needs

import server  # noqa: E402

WS = "11111111-1111-1111-1111-111111111111"


def _api(status: int, user: int = 7):
    def answer(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v2/mcp/delegations"
        assert request.headers["Authorization"] == "Bearer sldmt_k.s"
        body = {"workspace_id": WS, "delegation": delegation(user, WS, ["*"])}
        return httpx.Response(status, json=body)

    real = httpx.AsyncClient
    return lambda **kw: real(transport=httpx.MockTransport(answer), **kw)


def test_a_traded_token_carries_its_holders_delegation_not_a_header(monkeypatch):
    monkeypatch.setattr(server.httpx, "AsyncClient", _api(200))
    token = asyncio.run(server.PlatformAuth().verify_token("sldmt_k.s"))
    assert token.subject == WS
    monkeypatch.setattr(server, "get_access_token", lambda: token)
    forged = {"x-sld-user": delegation(99, WS, ["*"])}
    monkeypatch.setattr(server, "get_http_headers", lambda include_all=True: forged)
    assert server._caller().user_id == 7


def test_a_token_the_api_refuses_reads_nothing(monkeypatch):
    monkeypatch.setattr(server.httpx, "AsyncClient", _api(401))
    assert asyncio.run(server.PlatformAuth().verify_token("sldmt_k.s")) is None
