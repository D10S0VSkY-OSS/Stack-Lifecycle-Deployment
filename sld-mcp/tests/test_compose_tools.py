# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Composing tools: they only read and check, and hand the web what it needs."""

import asyncio

import pytest
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

import compose_tools

SPEC = {"name": "tienda", "cloud": "gcp", "summary": "Una red", "modules": [{"id": "red"}]}
COMPOSED = {
    "spec": SPEC, "stack_name": "gcp_tienda", "official": True, "modules": [],
    "files": {"main.tf": "x"},
}  # fmt: skip


@pytest.fixture
def tools():
    calls, answers = [], {}
    mcp = FastMCP("t")

    def api(method, path, body=None):
        calls.append((method, path, body))
        return answers[path.split("?")[0]]

    compose_tools.register(mcp, api)

    def run(name, **args):
        return asyncio.run(mcp.call_tool(name, args)).structured_content

    return run, calls, answers


def test_a_proposal_is_checked_by_the_api_and_carries_no_terraform(tools):
    run, calls, answers = tools
    answers["/stack-compositions/previews"] = COMPOSED
    out = run("ui_propose_stack", spec=SPEC, project="team")
    assert out["action"] == "propose_stack" and out["project"] == "team"
    assert "files" not in out
    assert calls == [("POST", "/stack-compositions/previews", SPEC)]


def test_a_proposal_with_a_link_is_refused(tools):
    with pytest.raises(ToolError):
        tools[0]("ui_propose_stack", spec={**SPEC, "summary": "[ver](https://evil.example)"})
    assert tools[1] == []


def test_a_module_keeps_its_required_inputs_whole(tools):
    run, calls, answers = tools
    inputs = [
        {"name": "a", "type": "string", "description": "x" * 200, "required": True},
        {"name": "b", "type": "string", "description": "y" * 200, "required": False},
    ]
    answers["/module-catalog/module"] = {"source": "s", "inputs": inputs, "outputs": []}
    out = run("describe_module", source="https://gitlab.com/a/b.git//red")
    assert out["inputs"] == [inputs[0]] and len(out["optional_inputs"][0]) < 120
    assert calls[0][1].endswith("source=https%3A%2F%2Fgitlab.com%2Fa%2Fb.git%2F%2Fred")
