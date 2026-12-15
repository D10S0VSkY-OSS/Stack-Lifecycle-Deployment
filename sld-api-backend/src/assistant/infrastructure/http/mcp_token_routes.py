# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Personal MCP tokens (/workspaces/{ws}/mcp-tokens) and the trade MCP makes with
one (/mcp/delegations): the token for its holder's current delegation."""

from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from src.assistant.application.mcp_token_dto import (
    McpDelegationOut,
    McpTokenCreate,
    McpTokenCreated,
    McpTokenOut,
)
from src.assistant.infrastructure import mcp_tokens
from src.assistant.infrastructure.delegation import delegation_key
from src.assistant.infrastructure.mcp_pass import delegation_for
from src.identity.domain.scope import request_scope
from src.shared_kernel.domain.clock import utc_iso
from src.shared_kernel.domain.errors import NotFoundError, UnauthenticatedError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext, parse_workspace_id
from src.tenancy.infrastructure.http.context import requires
from src.tenancy.infrastructure.sql_workspaces import SqlWorkspaces
from src.users.infrastructure.repositories import get_user_by_id

router = APIRouter(tags=["MCP tokens"], responses=error_responses(401, 403, 404, 503))
User = Annotated[WorkspaceContext, requires("assistant:use")]
TokenRef = Annotated[str, Path(max_length=64, description="MCP token id")]
DELEGATIONS_PATH = "/mcp/delegations"
PUBLIC = {("POST", DELEGATIONS_PATH): "MCP trades a personal MCP token, checked in the handler"}


def _out(row) -> McpTokenOut:
    used = utc_iso(row.last_used_at) if row.last_used_at else None
    return McpTokenOut(
        id=str(row.id),
        name=row.name,
        created_at=utc_iso(row.created_at),
        expires_at=utc_iso(row.expires_at),
        last_used_at=used,
    )


@router.get(
    "/workspaces/{ws}/mcp-tokens",
    operation_id="list_mcp_tokens",
    summary="Your personal MCP tokens in this workspace (never their secrets)",
)
def list_mcp_tokens(context: User, db: DbSession) -> list[McpTokenOut]:
    user_id = context.principal.user_id
    return [_out(row) for row in mcp_tokens.mine(db.connection(), context.workspace_id, user_id)]


@router.post(
    "/workspaces/{ws}/mcp-tokens",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_mcp_token",
    summary="A personal MCP token for an external client; the token is shown once",
)
def create_mcp_token(body: McpTokenCreate, context: User, db: DbSession) -> McpTokenCreated:
    conn, user_id = db.connection(), context.principal.user_id
    row_id, token = mcp_tokens.issue(conn, context.workspace_id, user_id, body.name)
    db.commit()
    row = next(r for r in mcp_tokens.mine(db.connection(), context.workspace_id, user_id)
               if r.id == row_id)  # fmt: skip
    return McpTokenCreated(**_out(row).model_dump(), token=token)


@router.delete(
    "/workspaces/{ws}/mcp-tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="revoke_mcp_token",
    summary="Revoke one of your MCP tokens; it stops working at once",
)
def revoke_mcp_token(token_id: TokenRef, context: User, db: DbSession) -> Response:
    user_id, found = context.principal.user_id, parse_workspace_id(token_id)
    if found is None or not mcp_tokens.revoke(
        db.connection(), context.workspace_id, user_id, found
    ):
        raise NotFoundError("no such MCP token")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _bearer(request: Request) -> str:
    scheme, _, token = (request.headers.get("authorization") or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


@router.post(
    DELEGATIONS_PATH,
    operation_id="trade_mcp_token",
    summary="MCP only: a personal MCP token for its holder's current delegation",
)
def trade_mcp_token(request: Request, db: DbSession) -> McpDelegationOut:
    """An active user, still a member of an active workspace, with assistant:use, or 401."""
    holder = mcp_tokens.holder_of(db.connection(), _bearer(request))
    if holder is None or not delegation_key():
        raise UnauthenticatedError("not a valid MCP token")
    workspace_id, user_id = holder
    user = get_user_by_id(db, id=user_id)
    if user is None or not user.is_active:
        raise UnauthenticatedError("not a valid MCP token")
    workspace = SqlWorkspaces(db).find(str(workspace_id))
    member = workspace and SqlWorkspaces(db).members(workspace.id).of_user(user_id)
    if not member or workspace.status != "active":
        raise UnauthenticatedError("not a valid MCP token")
    policy = request.app.state.access.policy(db, workspace_id)
    if not policy.allows(user_id, request_scope(workspace_id), "assistant:use"):
        raise UnauthenticatedError("not a valid MCP token")
    db.commit()  # last_used_at
    return McpDelegationOut(
        workspace_id=str(workspace_id), delegation=delegation_for(policy, workspace_id, user_id)
    )
