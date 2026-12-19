# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant's UI tools: chart proposals through the API, surfaces, choices."""

import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("SLD_SECRET_KEY", "test-secret-key-0123456789abcdef0123456789abcdef")
os.environ.setdefault("SLD_MCP_DELEGATION_KEY", "test-delegation-key")
os.environ.setdefault("SLD_MCP_DB_URL", "sqlite://")

import api_catalog  # noqa: E402
import server  # noqa: E402
import ui  # noqa: E402

WS = "aaaaaaaa-0000-0000-0000-000000000001"

SPEC = {
    "type": "bar",
    "title": "By squad",
    "query": {"metric": "deployments", "dimension": "squad"},
}
TABLE = {
    "columns": ["squad", "deployments"],
    "rows": [["red", 2]],
    "category_column": "squad",
    "value_columns": ["deployments"],
    "group_column": None,
}


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, str(body)

    def json(self):
        return self._body


@pytest.fixture
def api(monkeypatch):
    calls = []

    def request(method, url, json=None, headers=None, timeout=None):
        calls.append((method, url, json, (headers["Authorization"], headers["X-SLD-User"])))
        return FakeResponse(*answers.pop(0))

    answers = []
    monkeypatch.setattr(server.httpx, "request", request)
    monkeypatch.setattr(
        server,
        "_caller_headers",
        lambda: {"Authorization": "Bearer sldak_k.s", "X-SLD-User": "slddu.c.d"},
    )
    monkeypatch.setattr(server, "_caller", lambda: server.Caller(WS, 7, None))
    return calls, answers


def _tool(name):
    return getattr(server, name)


def test_propose_chart_asks_the_api_as_the_caller(api):
    calls, answers = api
    answers.append((200, TABLE))
    assert _tool("ui_propose_chart")(SPEC) == {"spec": SPEC, "table": TABLE}
    method, url, body, auth = calls[0]
    assert (method, body, auth) == ("POST", {"spec": SPEC}, ("Bearer sldak_k.s", "slddu.c.d"))
    assert url.endswith(f"/api/v2/workspaces/{WS}/dashboards/chart-data")


def test_an_api_refusal_is_a_tool_error(api):
    _, answers = api
    answers.append((422, {"detail": "a pie chart needs dimension"}))
    with pytest.raises(ValueError, match="422"):
        _tool("ui_propose_chart")(SPEC)


def test_surface_charts_are_filled_with_real_rows(api):
    _, answers = api
    answers.append((200, TABLE))
    components = [
        {"id": "root", "component": "Column", "children": ["c"]},
        {"id": "c", "component": "Chart", "spec": SPEC},
    ]
    out = _tool("ui_surface")("Deployments", components, {})
    laid_out = out["messages"][1]["updateComponents"]["components"]
    assert laid_out[1]["chart"] == {"spec": SPEC, "table": TABLE}
    assert out["messages"][0]["createSurface"]["catalogId"] == "sld/assistant/v1"


@pytest.mark.parametrize(
    "components",
    [
        [{"id": "x", "component": "Text", "text": "no root"}],
        [{"id": "root", "component": "Iframe"}],
        [{"id": "root", "component": "Column", "children": ["missing"]}],
        [
            {
                "id": "root",
                "component": "Button",
                "child": "root",
                "action": {"functionCall": {"call": "openUrl"}},
            }
        ],
        [
            {"id": "root", "component": "Column", "children": [f"c{i}" for i in range(5)]},
            *({"id": f"c{i}", "component": "Chart", "spec": SPEC} for i in range(5)),
        ],
    ],
)
def test_bad_surfaces_are_refused_before_any_api_call(api, components):
    calls, _ = api
    with pytest.raises(ui.UiError):
        _tool("ui_surface")("Title", components, {})
    assert calls == []


def test_choice_needs_two_to_five_short_options():
    assert ui.choice(" Which? ", ["a", " b ", ""]) == {
        "question": "Which?",
        "options": ["a", "b"],
        "status": ui.SHOWN,
    }
    with pytest.raises(ui.UiError):
        ui.choice("Which?", ["only"])


def test_list_dashboards_reads_the_api(api):
    calls, answers = api
    answers.append((200, {"items": [{"id": "d1"}], "next_cursor": None}))
    assert _tool("list_dashboards")() == [{"id": "d1"}]
    assert calls[0][0] == "GET" and calls[0][1].endswith(f"/api/v2/workspaces/{WS}/dashboards")


UNSAFE = [
    "[docs](https://evil.example/?d=secret)",
    "![x](x.png)",
    "see http://evil.example",
    "see https://evil.example",
    "//evil.example/pixel",
    "data:text/html;base64,AAAA",
    "javascript:alert(1)",
    "<img src=x>",
    "</b>",
    "visit www.evil.example",
    "ftp://evil.example/x",
    "mailto:me@evil.example",
    "smb:\\\\evil\\share",
    "\\\\evil\\share",
    "evil.example//x",
    "custom+scheme:/path",
    "&#104;ttps://evil.example",
    "&lt;img src=x&gt;",
    "[x]\\(evil.example)",
    "ht\ntps://evil.example",
    "ht\u200btps://evil.example",
    "\uff48\uff54\uff54\uff50\uff53\uff1a\uff0f\uff0fevil.example",
    "[docs][1]",
    "[docs] [1]",
    "see [1]\n[1]: evil.example",
]


def _text_surface(text):
    return [{"id": "root", "component": "Text", "text": text}]


@pytest.mark.parametrize("text", UNSAFE)
def test_links_urls_and_html_are_refused_in_components(api, text):
    with pytest.raises(ui.UiError):
        _tool("ui_surface")("Title", _text_surface(text), {})
    assert api[0] == []


@pytest.mark.parametrize("text", UNSAFE)
def test_links_urls_and_html_are_refused_in_the_data_model(api, text):
    with pytest.raises(ui.UiError):
        _tool("ui_surface")("Title", _text_surface("ok"), {"rows": [{"name": text}]})


@pytest.mark.parametrize("text", UNSAFE)
def test_links_urls_and_html_are_refused_in_titles_and_choices(text):
    with pytest.raises(ui.UiError):
        ui.surface(text[:80], _text_surface("ok"), {})
    with pytest.raises(ui.UiError):
        ui.choice("Which?", ["a", text[:60]])


def test_plain_text_is_allowed(api):
    text = "prod-vpc failed: 3 < 5 runs, metadata: ok, a/b path, 50% (ratio) [draft]"
    out = _tool("ui_surface")("Plain", _text_surface(text), {"note": text})
    assert out["messages"][1]["updateComponents"]["components"][0]["text"] == text


def test_chart_titles_are_plain_text(api):
    with pytest.raises(ui.UiError):
        _tool("ui_propose_chart")(SPEC | {"title": "[x](https://evil.example)"})
    assert api[0] == []


@pytest.mark.parametrize("key", ["[x](https://evil.example)", "a b", "", "k" * 65, "@path"])
def test_bad_data_keys_are_refused(api, key):
    with pytest.raises(ui.UiError):
        _tool("ui_surface")("Title", _text_surface("ok"), {"rows": [{key: "v"}]})
    assert api[0] == []


def test_component_keys_are_checked_too(api):
    bad = {"id": "root", "component": "Text", "text": "ok", "https://evil.example": 1}
    with pytest.raises(ui.UiError):
        _tool("ui_surface")("Title", [bad], {})


@pytest.mark.parametrize("junk", ["[" * 1_000_000, " \t" * 500_000, "[ \n" * 350_000])
def test_huge_input_is_refused_by_the_caps_quickly(api, junk):
    import time

    started = time.monotonic()
    for call in (
        lambda: _tool("ui_surface")("Title", _text_surface("ok"), {"note": junk}),
        lambda: _tool("ui_surface")("Title", _text_surface(junk), {}),
        lambda: _tool("ui_surface")(junk, _text_surface("ok"), {}),
        lambda: _tool("ui_ask_choice")(junk, ["a", "b"]),
        lambda: _tool("ui_propose_chart")(SPEC | {"title": junk}),
    ):
        with pytest.raises(ui.UiError):
            call()
    assert time.monotonic() - started < 0.5
    assert api[0] == []


def test_http_tools_refuse_without_both_halves(monkeypatch):
    monkeypatch.setattr(server, "get_access_token", lambda: None)
    assert _tool("platform_get")("/stacks") == {"error": "unauthenticated"}
    with pytest.raises(ValueError):
        _tool("list_dashboards")()


def test_the_catalog_reads_no_global_tables():
    paths = [path for path, _ in api_catalog.API_GET_CATALOG]
    assert not [p for p in paths if p.startswith(("/users", "/settings", "/members"))]


def test_the_catalog_is_the_apis_delegated_v2_list():
    """MCP offers exactly the reads the API lets a delegated call reach."""
    api = Path(__file__).resolve().parents[2] / "sld-api-backend/src/assistant/infrastructure"
    source = (api / "delegated_v2.py").read_text()
    listed = re.findall(r'^    "(/[^"]*)",$', source, re.MULTILINE)
    assert listed == [path for path, _ in api_catalog.API_GET_CATALOG]


def test_platform_get_calls_the_callers_own_workspace_in_v2(monkeypatch):
    seen = {}

    def get(url, params=None, headers=None, timeout=None):
        seen["url"] = url
        return FakeResponse(200, {"items": []})

    monkeypatch.setattr(server.httpx, "get", get)
    monkeypatch.setattr(server, "_caller_headers", lambda: {"Authorization": "x"})
    monkeypatch.setattr(server, "_caller", lambda: server.Caller(WS, 7, None))
    assert _tool("platform_get")("/deployments/42")["status_code"] == 200
    assert seen["url"].endswith(f"/api/v2/workspaces/{WS}/deployments/42")
    assert _tool("platform_get")("/api/v1/deployments/")["error"] == "path not allowed"
    assert _tool("platform_get")("/members")["error"] == "path not allowed"
