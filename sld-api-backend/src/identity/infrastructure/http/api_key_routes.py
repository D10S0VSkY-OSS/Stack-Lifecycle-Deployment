# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/api-keys of /api/v2."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from src.identity.application import api_keys as use_cases
from src.identity.application.api_key_dto import ApiKeyCreate, ApiKeyCreated, ApiKeyOut
from src.identity.infrastructure.sql_api_keys import SqlApiKeys
from src.identity.infrastructure.sql_roles import SqlRoles
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}/api-keys",
    tags=["API keys"],
    responses=error_responses(401, 403, 404, 503),
)

KeyRef = Annotated[str, Path(max_length=20, description="API key id")]
Manager = Annotated[WorkspaceContext, requires("api-keys:write")]


def _keys(db, context: WorkspaceContext) -> SqlApiKeys:
    return SqlApiKeys(db, context.workspace_id)


def _located(request: Request, response: Response, key_id: str) -> None:
    url = request.url_for("get_api_key", ws=request.path_params["ws"], key=key_id)
    response.headers["Location"] = str(url)


@router.get("", operation_id="list_api_keys", summary="API keys of the workspace")
def list_api_keys(
    context: Manager, db: DbSession, page: Annotated[PageQuery, Query()]
) -> PageOut[ApiKeyOut]:
    return use_cases.list_keys(_keys(db, context), page.request())


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_api_key",
    summary="Mint a key for yourself, optionally capped to a role; the secret is shown once",
    responses=error_responses(422),
)
def create_api_key(
    data: ApiKeyCreate, context: Manager, db: DbSession, request: Request, response: Response
) -> ApiKeyCreated:
    created = use_cases.mint_key(
        _keys(db, context), SqlRoles(db, context.workspace_id), context, data
    )
    _located(request, response, created.key.id)
    return created


@router.get("/{key}", operation_id="get_api_key", summary="One API key")
def get_api_key(key: KeyRef, context: Manager, db: DbSession) -> ApiKeyOut:
    return use_cases.get_key(_keys(db, context), key)


@router.post(
    "/{key}/rotations",
    status_code=status.HTTP_201_CREATED,
    operation_id="rotate_api_key",
    summary="New secret for your own key; the old one stops working",
    responses=error_responses(409),
)
def rotate_api_key(
    key: KeyRef, context: Manager, db: DbSession, request: Request, response: Response
) -> ApiKeyCreated:
    rotated = use_cases.rotate_key(_keys(db, context), context, key)
    _located(request, response, rotated.key.id)
    return rotated


@router.delete(
    "/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_api_key",
    summary="Revoke a key: it answers 401 from now on",
)
def delete_api_key(key: KeyRef, context: Manager, db: DbSession) -> None:
    use_cases.revoke_key(_keys(db, context), key)
