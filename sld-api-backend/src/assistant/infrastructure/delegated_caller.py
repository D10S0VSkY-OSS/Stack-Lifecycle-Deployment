# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""sld-mcp calling the API on a user's behalf (its HTTP tools).

The call carries a workspace credential (`Authorization: Bearer sldak_...`), or
the user's personal MCP token (`sldmt_...`), and the user's API-signed
delegation (`X-SLD-User`), all naming the same workspace (and user).
It acts as that user inside that workspace (their own permissions still apply),
and reaches only the routes listed below: reads with no side effect (a GET that
re-runs a plan or enqueues a task is not one). Either credential alone is 401.
"""

from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from src.assistant.infrastructure import mcp_tokens, workspace_credentials
from src.assistant.infrastructure.delegation import delegation_key, read
from src.composition.v1_workspace import resolve_delegated_workspace
from src.users.infrastructure import repositories as users

DELEGATION_HEADER = "x-sld-user"
_V1 = "/api/v1"
DELEGATED_READS: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", f"{_V1}{path}")
        for path in (
            "/",
            "/accounts/aws/",
            "/accounts/azure/",
            "/accounts/gcp/",
            "/accounts/custom_providers/",
            "/activity/all",
            "/budgets/finops-summary",
            "/dashboards/",
            "/deployments/",
            "/deployments/metrics/all",
            "/deployments/{deploy_id}",
            "/deployments/output/{deploy_id}",
            "/deployments/{deploy_id}/variables",
            "/deployments/{id}/tasks",
            "/integrations/",
            "/scans/",
            "/scans/{scan_id}",
            "/stacks/",
            "/stacks/{stack}",
            "/tasks/all",
            "/tasks/id/{task_id}",
            "/variables/json",
            "/variables/list",
            "/workflows/",
            "/workflows/runs/",
            "/workflows/runs/{run_id}",
        )
    }
    | {("POST", f"{_V1}/dashboards/data")}  # computes a chart, writes nothing
)
"""(method, route template) a delegated call may reach; everything else is 403."""


def _refused() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def is_delegated_read(request: Request) -> bool:
    route = request.scope.get("route")
    return (request.method, getattr(route, "path", None)) in DELEGATED_READS


DELEGATED_PREFIXES = (workspace_credentials.PREFIX, mcp_tokens.PREFIX)


def _holder(db: Session, credential: str) -> tuple | None:
    """(workspace, user or None): a workspace credential names no user."""
    if credential.startswith(mcp_tokens.PREFIX):
        return mcp_tokens.holder_of(db.connection(), credential)
    workspace_id = workspace_credentials.workspace_of(db.connection(), credential)
    return (workspace_id, None) if workspace_id else None


def _matches(holder, claims) -> bool:
    workspace_id, user_id = holder
    same_user = user_id is None or int(claims.get("u", -1)) == user_id
    return claims.get("w") == str(workspace_id) and same_user


def delegated_user(db: Session, request: Request, credential: str):
    """The delegated user, with the session bound to the credential's workspace."""
    claims = read(delegation_key(), request.headers.get(DELEGATION_HEADER, ""))
    holder = _holder(db, credential)
    if claims is None or holder is None or not _matches(holder, claims):
        raise _refused()
    workspace_id = holder[0]
    if not is_delegated_read(request):
        raise HTTPException(status_code=403, detail="A delegated call only reads")
    user = users.get_user_by_id(db, id=int(claims["u"]))
    if user is None or not user.is_active:
        raise _refused()
    resolve_delegated_workspace(db, request, user, workspace_id)
    return user
