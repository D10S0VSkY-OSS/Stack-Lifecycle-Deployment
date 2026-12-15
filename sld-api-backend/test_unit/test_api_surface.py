# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The service answers on /api/v2 only: main.py mounts the v2 app and nothing else.

Read statically, since importing main migrates the database. A route added beside v2
(a new v1-style router, the docs of the root app) fails here.
"""

import ast
from pathlib import Path

MAIN = Path(__file__).resolve().parent.parent / "main.py"


def _app_calls():
    tree = ast.parse(MAIN.read_text())
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "app"
        ):
            yield node.func.attr, node


def test_main_mounts_only_the_v2_app():
    calls = list(_app_calls())
    mounts = [call for name, call in calls if name == "mount"]
    assert len(mounts) == 1 and ast.unparse(mounts[0].args[0]) == "API_V2"
    routed = {name for name, _ in calls} & {
        "include_router",
        "add_api_route",
        "get",
        "post",
        "put",
        "patch",
        "delete",
        "route",
    }
    assert not routed, f"routes outside /api/v2: {routed}"


def test_the_root_app_publishes_no_docs():
    source = MAIN.read_text()
    for setting in ("openapi_url=None", "docs_url=None", "redoc_url=None"):
        assert setting in source, setting
