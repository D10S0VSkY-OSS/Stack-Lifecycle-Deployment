# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant's UI actions: schemas exposed over MCP and the page allowlist."""

import asyncio
import os

import pytest

os.environ.setdefault("SLD_MCP_DELEGATION_KEY", "test-delegation-key")
os.environ.setdefault("SLD_MCP_DB_URL", "sqlite://")

import server  # noqa: E402
import ui_actions  # noqa: E402
from ui import UiError  # noqa: E402

ROWS = [{"id": 7, "name": "vpc-dev"}, {"id": 9, "name": "eks-prod"}]
UI_ACTIONS = {
    "ui_navigate", "ui_open_deployment", "ui_filter_deployments",
    "ui_open_panel", "ui_toggle_theme", "ui_highlight",
}  # fmt: skip


def _fake_scoped(caller, sql, where, params, limit, tail="", reach=None):
    """The rows `_visible_deployment` would get back for its id or name filter."""
    if "id" in params:
        return [r for r in ROWS if r["id"] == params["id"]]
    return [r for r in ROWS if r["name"].lower() == params["name"]]


def _tool(name):
    return getattr(server, name)


def test_every_ui_action_is_an_mcp_tool_with_its_schema():
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    assert UI_ACTIONS <= set(tools)
    assert tools["ui_navigate"].parameters["required"] == ["path"]
    assert tools["ui_open_panel"].parameters["required"] == ["panel"]
    assert set(tools["ui_filter_deployments"].parameters["properties"]) == {
        "status", "environment", "query", "cloud", "engine",
    }  # fmt: skip


@pytest.mark.parametrize("path", ["/", "/deploys", "/deploys/42", "/tasks/ab-12.c", "/stacks/"])
def test_known_pages_navigate(path):
    out = _tool("ui_navigate")(path, "Despliegues")
    assert out["action"] == "navigate"
    assert out["path"] == ("/" + path.strip("/") if path != "/" else "/")


@pytest.mark.parametrize(
    "path",
    [
        "deploys", "/deploys/abc", "/deploys/../users", "//evil.example",
        "https://evil.example/deploys", "/deploys?q=x", "/admin", "/tasks/.hidden",
        "/auth/login", "/deploys/42/destroy",
    ],
)  # fmt: skip
def test_other_paths_are_refused(path):
    with pytest.raises(UiError):
        _tool("ui_navigate")(path)


def test_a_title_with_a_link_is_refused():
    with pytest.raises(UiError):
        ui_actions.navigate("/deploys", "[x](https://evil.example)")


def test_open_deployment_by_name_or_id(monkeypatch):
    monkeypatch.setattr(server, "_scoped", _fake_scoped)
    by_name = _tool("ui_open_deployment")(name="VPC-dev")
    assert by_name == {"action": "navigate", "path": "/deploys/7", "title": "vpc-dev"}
    assert _tool("ui_open_deployment")(id=9)["path"] == "/deploys/9"
    with pytest.raises(UiError):
        _tool("ui_open_deployment")(name="missing")


def test_open_panel_only_known_panels(monkeypatch):
    monkeypatch.setattr(server, "_scoped", _fake_scoped)
    assert _tool("ui_open_panel")("outputs", id=7)["path"] == "/deploys/7?panel=outputs"
    with pytest.raises(UiError):
        _tool("ui_open_panel")("variables", id=7)


def test_filters_build_the_board_url():
    out = _tool("ui_filter_deployments")("failed", "prod", "vpc core")
    assert out == {"action": "navigate", "path": "/deploys?status=failed&env=prod&q=vpc+core"}
    assert _tool("ui_filter_deployments")()["path"] == "/deploys"
    with pytest.raises(UiError):
        _tool("ui_filter_deployments")(status="exploded")
    tabbed = _tool("ui_filter_deployments")(cloud="gcp", engine="pulumi")
    assert tabbed["path"] == "/deploys?cloud=gcp&engine=pulumi"
    with pytest.raises(UiError):
        _tool("ui_filter_deployments")(cloud="mars")


def test_theme_and_highlight_are_allowlisted():
    assert _tool("ui_toggle_theme")() == {"action": "toggle_theme", "theme": None}
    assert _tool("ui_toggle_theme")("dark")["theme"] == "dark"
    assert _tool("ui_highlight")("destroy") == {"action": "highlight", "target": "destroy"}
    for bad in (lambda: _tool("ui_toggle_theme")("pink"), lambda: _tool("ui_highlight")("x")):
        with pytest.raises(UiError):
            bad()
