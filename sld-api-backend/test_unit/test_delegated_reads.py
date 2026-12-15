# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Every v2 route a delegated MCP call may reach exists, and none of them enqueues
work or writes: no dependency behind it calls the task queue or commits."""

import inspect
import re
from pathlib import Path

from fastapi import FastAPI

MCP_SERVER = Path(__file__).resolve().parents[2] / "sld-mcp" / "server.py"
MCP_CATALOG = MCP_SERVER.with_name("api_catalog.py")
SIDE_EFFECTS = re.compile(r"\basync_\w+\(|send_task|\.commit\(|\.add\(|\.delete\(|requests\.post")


def _calls(dependant) -> list:
    call = dependant.call  # security schemes are objects, not code of ours
    found = [call] if inspect.isfunction(call) or inspect.ismethod(call) else []
    for child in dependant.dependencies:
        found += _calls(child)
    return found


def test_the_mcp_catalog_asks_only_for_delegated_reads():
    """MCP's platform_get forwards to v2 now, inside the pass's own workspace."""
    from src.assistant.infrastructure.delegated_v2 import DELEGATED_V2

    catalog = re.findall(r'^    \("(/[^"]*)", "', MCP_CATALOG.read_text(), re.MULTILINE)
    assert catalog and all(DELEGATED_V2.allows("GET", f"/workspaces/w{p}") for p in catalog)
    assert "/api/v1/" not in MCP_SERVER.read_text()  # no tool reads v1 any more


def _v2_routes() -> dict[tuple[str, str], object]:
    from src.cloud_accounts.infrastructure.http import routes as cloud_accounts
    from src.composition.api_v2 import CONTEXT_ROUTES
    from src.tenancy.infrastructure.http import project_routes
    from src.tenancy.infrastructure.http import routes as tenancy

    app = FastAPI()
    for module in (tenancy, project_routes, cloud_accounts, *CONTEXT_ROUTES):
        app.include_router(module.router)
    return {(m, r.path): r for r in app.routes for m in getattr(r, "methods", ())}


def test_every_delegated_v2_read_is_a_real_route_without_side_effects():
    from src.assistant.infrastructure.delegated_v2 import DELEGATED_V2

    routes = _v2_routes()
    for listed in DELEGATED_V2.routes:
        key = (listed.method, listed.path)
        assert key in routes, f"{key} is not a v2 route"
        for call in _calls(routes[key].dependant):
            source = inspect.getsource(call)
            assert not SIDE_EFFECTS.search(source), f"{key}: {call.__qualname__} has side effects"
