# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SLD MCP server (FastMCP, read-only, authenticated, one workspace per call).

- Auth: the workspace's assistant credential (Bearer `sldak_...`) plus the asking
  user's API-signed delegation (`X-SLD-User`); the effective scope is their
  intersection (tenant_scope.py). Either alone reads nothing. An external client
  may instead send a personal MCP token (Bearer `sldmt_...`): MCP trades it at the
  API for its holder's delegation on every call.
- No free-form SQL: every tool is a fixed, parameterised SELECT filtered by
  `workspace_id = :ws` and the user's projects, run with the RLS setting so the
  database enforces the tenant as well.
- The HTTP tools forward both halves to the API, which acts as the delegated
  user inside the credential's workspace and only reads.
Fail-closed: refuses to start without SLD_MCP_DELEGATION_KEY.
"""

import json
import os
from urllib.parse import quote

import httpx
from fastmcp import FastMCP
from fastmcp.server.dependencies import get_access_token, get_http_headers
from fastmcp.server.auth import AccessToken, TokenVerifier
from sqlalchemy import create_engine

import api_catalog
import ui
import compose_tools
import overview_tools
import ui_actions
from tenant_scope import (
    Caller,
    caller_of,
    credential_workspace,
    read_delegation,
    scoped_rows,
    place_clause,
    stack_visible,
    task_clause,
    tenant_clause,
)

if not os.getenv("SLD_MCP_DELEGATION_KEY"):
    raise RuntimeError("SLD_MCP_DELEGATION_KEY is required (must match the platform API).")

DB_URL = os.getenv(
    "SLD_MCP_DB_URL",
    "{engine}://{u}:{p}@{h}:{port}/{db}".format(
        engine=os.getenv("DB_ENGINE", "postgresql+psycopg"),
        u=quote(os.getenv("DB_USERNAME", "root"), safe=""),
        p=quote(os.getenv("DB_PASS", "123"), safe=""),
        h=os.getenv("DB_HOST", "pgdb"),
        port=os.getenv("DB_PORT", "5432"),
        db=os.getenv("DB_NAME", "restapi"),
    ),
)
IS_POSTGRES = DB_URL.startswith("postgresql")
MAX_ROWS_CAP = int(os.getenv("SLD_MCP_MAX_ROWS", "500"))

# Base URL of the platform REST API. The `platform_get` tool forwards read-only
# GETs here, carrying the caller's own token, so the API enforces the same
# per-user scope/permissions and secret-redaction it applies to every client.
API_ROOT = os.getenv("SLD_API_URL", "http://api-backend:8000").rstrip("/")
API_TIMEOUT = float(os.getenv("SLD_MCP_API_TIMEOUT", "20"))
# A cloud inventory waits for the scan worker and the cloud's own API (the API gives up at 90).
INVENTORY_TIMEOUT = 100.0
# Cap the forwarded response so a huge payload can't blow up the model context.
API_MAX_CHARS = int(os.getenv("SLD_MCP_API_MAX_CHARS", "60000"))

# Non-sensitive, operational tables only. Credential/identity tables
# (users, *_provider, integrations) are intentionally excluded.
ALLOWED_TABLES = {
    "deployments",
    "stacks",
    "tasks",
    "celery_taskmeta",
    "activity_logs",
    "workflows",
    "workflow_runs",
    "workflow_run_nodes",
    "scan_results",
}

engine = create_engine(DB_URL, pool_pre_ping=True, pool_recycle=280)


class PlatformAuth(TokenVerifier):
    """Only a workspace assistant credential (`sldak_...`, tenant_scope.py) is a
    bearer here; the asking user comes with it in X-SLD-User, checked per call.
    Personal API keys and platform JWTs no longer reach MCP: alone, neither says
    which workspace nor which user's rights (decision 3)."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if (token or "").startswith(MCP_TOKEN_PREFIX):
            return await _traded(token)
        try:
            with engine.connect() as conn:
                workspace_id = credential_workspace(conn, (token or "").strip())
        except Exception:
            return None
        if workspace_id is None:
            return None
        return AccessToken(
            token=token, client_id=f"ws:{workspace_id}", scopes=[], subject=workspace_id
        )


MCP_TOKEN_PREFIX = "sldmt_"


async def _traded(token: str) -> AccessToken | None:
    """A personal MCP token for its holder's delegation, decided by the API.
    shortcut: one API call per MCP request; cache by token for a minute if it shows."""
    try:
        async with httpx.AsyncClient(timeout=API_TIMEOUT) as client:
            answer = await client.post(
                f"{API_ROOT}/api/v2/mcp/delegations", headers={"Authorization": f"Bearer {token}"}
            )
    except httpx.HTTPError:
        return None
    if answer.status_code != 200:
        return None
    found = answer.json()
    return AccessToken(
        token=token,
        client_id=f"mt:{found['workspace_id']}",
        scopes=[],
        subject=found["workspace_id"],
        claims={"delegation": found["delegation"]},
    )


def _delegation() -> str:
    """The caller's delegation: the one a personal token was traded for, else the header."""
    tok = get_access_token()
    traded = ((getattr(tok, "claims", None) or {}) if tok else {}).get("delegation")
    return traded or get_http_headers(include_all=True).get("x-sld-user", "")


mcp = FastMCP("sld-db", auth=PlatformAuth())

# ---------------------------------------------------------------------------
# Identity + per-squad scoping. There is NO free-form SQL: every tool below is a
# fixed, read-only, parameterized query whose results are scoped to the
# caller's squad(s) by their role. The caller's identity is resolved from the
# AUTHENTICATED token's subject (a user id) — never from a client argument.
# ---------------------------------------------------------------------------
DELEGATION_KEY = (os.getenv("SLD_MCP_DELEGATION_KEY") or "").encode()


def _caller() -> Caller | None:
    """Workspace credential AND the user's delegation, same workspace; else nothing."""
    tok = get_access_token()
    workspace_id = getattr(tok, "subject", None) if tok else None
    return caller_of(workspace_id, read_delegation(DELEGATION_KEY, _delegation()))


def _clamp(limit: int) -> int:
    return max(1, min(int(limit or 50), MAX_ROWS_CAP))


def _scoped(
    caller: Caller | None,
    sql: str,
    where: list[str],
    params: dict,
    limit: int,
    alias: str = "",
    tail: str = "",
    reach=tenant_clause,
) -> list[dict]:
    """Run a fixed query inside the caller's workspace and reach; nobody: nothing.
    `reach`: tenant_clause (rows with a project only), place_clause (with an
    environment too) or task_clause (tasks, through their deployment)."""
    if caller is None:
        return []
    clause, tenant = reach(caller, alias, IS_POSTGRES)
    full = f"{sql} WHERE " + " AND ".join([clause, *where]) + tail
    return scoped_rows(
        engine, caller, full, params | tenant | {"lim": _clamp(limit)}, _clamp(limit)
    )


def _optional(filters: dict[str, tuple[str, object]]) -> tuple[list[str], dict]:
    """{param: (condition, value)} -> the conditions whose value was given."""
    given = {k: v for k, v in filters.items() if v[1]}
    return [cond for cond, _ in given.values()], {k: value for k, (_, value) in given.items()}


@mcp.tool
def list_deployments(
    environment: str | None = None, status: str | None = None, limit: int = 100
) -> list[dict]:
    """Deployments of your workspace you may read. Optional environment and status."""
    where, params = _optional(
        {"env": ("environment = :env", environment), "act": ("action = :act", status)}
    )
    sql = (
        "SELECT id, name, squad, environment, stack_name, stack_branch, action, "
        "username, start_time, destroy_time FROM deployments"
    )
    tail = " ORDER BY id DESC LIMIT :lim"
    return _scoped(_caller(), sql, where, params, limit, tail=tail, reach=place_clause)


@mcp.tool
def deployment_stats() -> dict:
    """Deployment counts (total, by squad, by environment) within your scope."""
    caller = _caller()
    count = "SELECT {col} COUNT(*) AS n FROM deployments"
    group = " GROUP BY {col} ORDER BY n DESC LIMIT :lim"

    def counted(col: str, limit: int, tail: str = "") -> list[dict]:
        return _scoped(caller, count.format(col=col), [], {}, limit, "", tail, place_clause)

    total = counted("", 1)
    by = {col: counted(f"{col},", 100, group.format(col=col)) for col in ("squad", "environment")}
    n = total[0]["n"] if total else 0
    return {"total": n, "by_squad": by["squad"], "by_environment": by["environment"]}


@mcp.tool
def list_stacks(limit: int = 100) -> list[dict]:
    """Stacks your projects may use (a stack shared with every project included)."""
    caller = _caller()
    if caller is None:
        return []
    sql = (
        "SELECT id, stack_name, git_repo, branch, squad_access, iac_type, tf_version, "
        "project_ids FROM stacks WHERE workspace_id = :ws ORDER BY id DESC"
    )
    rows = scoped_rows(engine, caller, sql, {"ws": caller.workspace_id}, MAX_ROWS_CAP)
    visible = [r for r in rows if stack_visible(caller, r.pop("project_ids"))]
    return visible[: _clamp(limit)]


@mcp.tool
def list_tasks(status: str | None = None, limit: int = 50) -> list[dict]:
    """Recent task executions (with status) within your scope."""
    where, params = _optional({"st": ("m.status = :st", status)})
    sql = (
        "SELECT t.task_id, t.task_name, t.action, t.squad, m.status "
        "FROM tasks t LEFT JOIN celery_taskmeta m ON m.task_id = t.task_id"
    )
    tail = " ORDER BY t.created_at DESC LIMIT :lim"
    return _scoped(_caller(), sql, where, params, limit, "t.", tail, task_clause)


@mcp.tool
def task_failures(limit: int = 10) -> list[dict]:
    """Recent FAILED tasks with the tail of their error, within your scope."""
    sql = (
        "SELECT t.task_name, t.action, t.squad, m.traceback "
        "FROM celery_taskmeta m JOIN tasks t ON t.task_id = m.task_id"
    )
    tail = " ORDER BY m.id DESC LIMIT :lim"
    failed = ["m.status = 'FAILURE'"]
    rows = _scoped(_caller(), sql, failed, {}, limit, "t.", tail, task_clause)
    for r in rows:
        tb = (r.pop("traceback", None) or "").strip()
        r["error"] = ("…" + tb[-800:]) if len(tb) > 800 else tb
    return rows


@mcp.tool
def security_scans(environment: str | None = None, limit: int = 50) -> list[dict]:
    """Security scan results (severity counts) within your scope."""
    where, params = _optional({"env": ("environment = :env", environment)})
    sql = (
        "SELECT id, provider, squad, environment, status, fail_count, pass_count, created_at "
        "FROM scan_results"
    )
    tail = " ORDER BY id DESC LIMIT :lim"
    return _scoped(_caller(), sql, where, params, limit, tail=tail, reach=place_clause)


@mcp.tool
def list_workflows(limit: int = 50) -> list[dict]:
    """Workflows within your scope."""
    sql = "SELECT id, name, squad, description FROM workflows"
    return _scoped(_caller(), sql, [], {}, limit, tail=" ORDER BY id DESC LIMIT :lim")


@mcp.tool
def workflow_runs(status: str | None = None, limit: int = 50) -> list[dict]:
    """Recent workflow runs within your scope."""
    where, params = _optional({"st": ("status = :st", status)})
    sql = "SELECT id, workflow_id, squad, status FROM workflow_runs"
    return _scoped(_caller(), sql, where, params, limit, tail=" ORDER BY id DESC LIMIT :lim")


# ---------------------------------------------------------------------------
# Whole-platform read via the REST API. The direct-DB tools above are fast,
# curated summaries; these two give the agent the FULL read surface of the
# platform by forwarding any allowlisted GET to the API as the caller.
# ---------------------------------------------------------------------------
@mcp.tool
def list_api_endpoints() -> list[dict]:
    """List the read-only (GET) endpoints of your workspace you can call via
    `platform_get`. Use `{...}` segments as placeholders (e.g.
    `/deployments/{deployment_id}` -> `/deployments/42`)."""
    return [{"path": tmpl, "summary": summary} for tmpl, summary in api_catalog.API_GET_CATALOG]


@mcp.tool
def platform_get(path: str, query: dict | None = None) -> dict:
    """Call a read-only endpoint of your workspace and return its JSON. `path` must be
    one of the GET endpoints from `list_api_endpoints` (placeholders filled in, e.g.
    `/deployments/42`), without any workspace prefix. The call is made AS YOU: the API
    enforces your permissions and scope and never returns secrets. `query` is an
    optional dict of querystring filters. Read-only: only GET is ever issued."""
    path = (path or "").strip()
    if not path.startswith("/"):
        path = "/" + path
    # Drop any querystring the caller inlined; use the `query` arg instead.
    bare = path.split("?", 1)[0]
    if not api_catalog.allowed(bare):
        return {
            "error": "path not allowed",
            "detail": f"{bare} is not an exposed GET endpoint. Call list_api_endpoints first.",
        }
    try:
        headers, url = _caller_headers(), API_ROOT + _v2(bare)
    except ValueError:
        return {"error": "unauthenticated"}
    try:
        resp = httpx.get(
            url,
            params=query or None,
            headers=headers,
            timeout=INVENTORY_TIMEOUT if bare.startswith("/cloud-inventory/") else API_TIMEOUT,
        )
    except httpx.HTTPError as err:
        return {"error": "request failed", "detail": str(err)}
    try:
        body = resp.json()
    except ValueError:
        text_body = resp.text or ""
        return {"status_code": resp.status_code, "text": text_body[:API_MAX_CHARS]}
    # Cap the serialized payload so a huge list can't overflow the context window.
    if len(json.dumps(body, default=str)) > API_MAX_CHARS:
        capped = body[:50] if isinstance(body, list) else body
        return {
            "status_code": resp.status_code,
            "truncated": True,
            "note": f"Response exceeded {API_MAX_CHARS} chars; narrow with query filters or fetch a single id.",
            "data": capped,
        }
    return {"status_code": resp.status_code, "data": body}


# ---------------------------------------------------------------------------
# Chat UI for the SLD assistant: payloads the web draws from the tool result.
# Chart rows are computed by the API as the caller (same scope, same rules as
# the dashboards); the agent never saves a chart, the person adds it.
# ---------------------------------------------------------------------------
def _caller_headers() -> dict[str, str]:
    """Both halves of the caller, as the API takes them; nothing without both."""
    tok = get_access_token()
    raw = getattr(tok, "token", None) if tok else None
    delegation = _delegation()
    if not raw or _caller() is None:
        raise ValueError("unauthenticated")
    return {
        "Authorization": f"Bearer {raw}",
        "X-SLD-User": delegation,
        "Accept": "application/json",
    }


def _v2(path: str) -> str:
    """`path` inside the caller's own workspace in /api/v2, never one a model names."""
    caller = _caller()
    if caller is None:
        raise ValueError("unauthenticated")
    return f"/api/v2/workspaces/{caller.workspace_id}{path}"


def _api(method: str, path: str, body: dict | None = None):
    """JSON of a call to `path` of the caller's workspace (/api/v2), made as the caller;
    an API refusal becomes a tool error."""
    resp = httpx.request(
        method,
        API_ROOT + _v2(path),
        json=body,
        headers=_caller_headers(),
        timeout=API_TIMEOUT,
    )
    if resp.status_code >= 400:
        raise ValueError(f"{path} answered {resp.status_code}: {resp.text[:500]}")
    return resp.json()


def _chart(spec: dict) -> dict:
    ui.check_spec(spec)
    return {"spec": spec, "table": _api("POST", "/dashboards/chart-data", {"spec": spec})}


@mcp.tool
def ui_propose_chart(spec: dict) -> dict:
    """Draw a chart in the chat that the person can add to a dashboard with one click.
    Use it when they ask for a chart, then comment on it briefly. `spec` is
    {"type": bar|line|area|pie|table|kpi, "title": str, "query": {"metric":
    deployments|runs|failures|apply_duration|cost, "dimension": squad|environment|stack|
    provider|engine|status|action|drift or null, "grain": day|week|month or null, "period":
    last_7_days|last_30_days|last_90_days|year_to_date|all_time, "filters": {dimension:
    [values]}, "limit": 1-50}, "options": {"stacked", "horizontal", "show_values"}}.
    kpi: no dimension, no grain; pie: a dimension, no grain; line/area: a grain.
    status only for deployments/runs, action not for deployments, drift only for
    deployments; cost (estimated USD/month) takes no grain. apply_duration is the
    average run time in minutes."""
    return _chart(spec)


@mcp.tool
def ui_ask_choice(question: str, options: list[str]) -> dict:
    """Ask the person to pick one of 2-5 short options with a click (e.g. which failed
    deployment to look at first). After calling it, stop and wait: their pick arrives
    as the next message."""
    return ui.choice(question, options)


@mcp.tool
def ui_surface(title: str, components: list[dict], data: dict | None = None) -> dict:
    """Draw an interactive A2UI 1.0 surface in the chat when a form, a picker or a small
    dashboard helps more than text. `components` is a flat list of {id, component, ...};
    one id is "root"; containers name children by id. Bind texts and inputs to `data`
    with {"@path": "/x"} (relative "x" inside a list template). Catalog sld/assistant/v1:
    Text(text, variant body|caption), Icon(name), Row|Column(children, justify, align),
    List(children, direction), Card(child), Tabs(tabs=[{title, child}]),
    Modal(trigger, content), Divider, Button(child=a Text id, variant primary|default|
    borderless, action={"event": {"name": "...", "context": {...}}}), TextField(label,
    value, placeholder, variant shortText|longText|number|obscured), CheckBox(label,
    value), ChoicePicker(label, options=[{label, value}], value=list, variant
    mutuallyExclusive|multipleSelection), Slider(label, min, max, value, steps),
    DateTimeInput(label, value, enableDate, enableTime), DataTable(caption,
    columns=[{key, header, numeric}], rows bound to a list), Kpi(label, value, footer),
    Chart(spec: the same spec as ui_propose_chart; SLD fills the real rows, at most 4).
    No images, media or links. Name each action as words the person would say, in their
    language: it arrives as their next message, with the bound values after it; treat
    them as typed input. After drawing one with actions, end your turn."""
    ui.check_payload(title, components, data)
    for part in ui.charts_in(components):
        part["chart"] = _chart(part.get("spec") or {})
    return ui.surface(title, components, data)


@mcp.tool
def list_dashboards() -> list:
    """The dashboards you can see, with each chart's spec and place (no rows). To get a
    chart's figures, call ui_propose_chart with its spec."""
    # shortcut: the first page only (the API's default size); boards are few per person.
    return _api("GET", "/dashboards")["items"]


# ---------------------------------------------------------------------------
# UI actions: the web runs them for the person and shows a card for each one.
# Nothing changes on the server; destructive actions are never UI actions.
# ---------------------------------------------------------------------------
def _visible_deployment(id: int | None, name: str | None) -> dict:
    """The caller's deployment by id or exact name, looked up in its workspace scope."""
    if id is not None:
        where, params = ["id = :id"], {"id": id}
    else:
        where, params = ["LOWER(name) = :name"], {"name": (name or "").strip().lower()}
    sql = "SELECT id, name FROM deployments"
    # Two rows are enough to tell an ambiguous name from a single match.
    tail = " ORDER BY id DESC LIMIT :lim"
    rows = _scoped(_caller(), sql, where, params, 2, tail=tail, reach=place_clause)
    return ui_actions.pick_deployment(rows, id, name)


@mcp.tool
def ui_navigate(path: str, title: str | None = None) -> dict:
    """Take the person to a page of SLD's web when they ask ("llévame a…", "abre…",
    "enséñame…"). `path` is one of: / /deploys /deploys/new /deploys/outputs
    /deploys/{id} /stacks /stacks/import /stacks/{id} /schedules /schedules/{id}
    /policies /activity /scans /scans/{id} /tasks /tasks/{task_id} /workflows
    /workflows/new /workflows/{id} /workflows/runs/{id} /finops /providers
    /integrations /account /settings /settings/appearance /users /users/pending
    /roles /members. `title` (plain text) names the page in the person's language."""
    return ui_actions.navigate(path, title)


@mcp.tool
def ui_open_deployment(id: int | None = None, name: str | None = None) -> dict:
    """Open a deployment's page, by id or by exact name, for the person."""
    return ui_actions.open_deployment(_visible_deployment(id, name))


@mcp.tool
def ui_filter_deployments(
    status: str | None = None,
    environment: str | None = None,
    query: str | None = None,
    cloud: str | None = None,
    engine: str | None = None,
) -> dict:
    """Show the deployments board filtered. `status` is a board column: pending,
    planning, planned, applying, deployed, failed or destroyed; `environment` an exact
    environment; `query` words matched against name, stack, project and owner; `cloud`
    aws, gcp, azure, kubernetes or other (the provider tab); `engine` terraform, tofu,
    terragrunt, pulumi, cloudformation, cdk, ansible, helm or kustomize."""
    return ui_actions.filter_deployments(status, environment, query, cloud, engine)


@mcp.tool
def ui_open_panel(panel: str, id: int | None = None, name: str | None = None) -> dict:
    """Open a deployment (by id or exact name) with one panel shown: `panel` is logs,
    outputs or resources."""
    return ui_actions.open_panel(_visible_deployment(id, name), panel)


@mcp.tool
def ui_toggle_theme(theme: str | None = None) -> dict:
    """Switch the web between light and dark: `theme` light or dark, or none to flip."""
    return ui_actions.toggle_theme(theme)


@mcp.tool
def ui_highlight(target: str) -> dict:
    """Point at a button of the deployment page on screen so the person finds it and
    clicks it themselves: plan, redeploy, edit, drift, outputs, resources, destroy or
    delete. Use it after ui_open_deployment for anything you may not do (apply,
    destroy, delete)."""
    return ui_actions.highlight(target)


# Looked up per call, so tests can stand in for the API.
overview_tools.register(mcp, lambda *args: _api(*args))
compose_tools.register(mcp, lambda *args: _api(*args))


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=int(os.getenv("SLD_MCP_PORT", "9009")),
    )
