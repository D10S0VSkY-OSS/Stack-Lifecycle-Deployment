# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The assistant in /api/v2, under /workspaces/{ws}/assistant: chat (AG-UI), runs,
conversations, notices, look and model connection. The handlers stay as they are; in the v2 app their
caller and session come from the workspace context (membership checked, session bound
to the workspace, access decider attached), never from the v1 X-Workspace rules."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from src.assistant.infrastructure.http import (
    chat_routes,
    connection_routes,
    conversation_routes,
    inbox_routes,
)
from src.identity.infrastructure.v1_access import attach
from src.shared.security import deps
from src.shared_kernel.domain.errors import ForbiddenError, UnauthenticatedError
from src.shared_kernel.infrastructure.http import DbSession
from src.tenancy.infrastructure.http.context import CurrentWorkspace
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.users.infrastructure.models import User

router = APIRouter(prefix="/workspaces/{ws}/assistant", tags=["Assistant"])


def _operation_id(route: APIRoute) -> str:
    return route.name  # the handler's own name: list_notices, save_conversation...


for assistant_router in (
    chat_routes.router,
    connection_routes.router,
    conversation_routes.router,
    inbox_routes.router,
):
    router.include_router(assistant_router, generate_unique_id_function=_operation_id)


def assistant_caller(context: CurrentWorkspace, db: DbSession, request: Request) -> User:
    # a role-capped key would get an uncapped delegation for MCP: refused
    if context.principal.api_key_role_id is not None:
        raise ForbiddenError(
            "a role-capped API key cannot use the assistant", "API_KEY_NOT_ALLOWED"
        )
    attach(db, request.app.state.access)
    bind_workspace(db, context.workspace_id)
    user = db.get(User, context.principal.user_id)
    if user is None or not user.is_active:
        raise UnauthenticatedError("inactive user")
    return user


def bound_session(_caller: Annotated[User, Depends(assistant_caller)], db: DbSession) -> Session:
    # FastAPI caches an override under the original dependency: mapping get_db straight to
    # db_session would hand the handlers a second, unscoped session. This is the bound one.
    return db


# The v1 dependencies the handlers declare, resolved the v2 way in the v2 app only.
OVERRIDES = {deps.get_current_active_user: assistant_caller, deps.get_db: bound_session}
