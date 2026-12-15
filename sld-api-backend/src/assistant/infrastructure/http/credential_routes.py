# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/assistant-credential: which key the assistant uses; owner rotation."""

from typing import Annotated

from fastapi import APIRouter, status
from pydantic import BaseModel

from src.assistant.infrastructure import workspace_credentials
from src.shared_kernel.domain.clock import utc_iso
from src.shared_kernel.domain.errors import ForbiddenError, NotFoundError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Assistant credential"],
    responses=error_responses(401, 403, 404, 503),
)
Manager = Annotated[WorkspaceContext, requires("workspace:manage")]


class CredentialOut(BaseModel):
    key_id: str
    rotated_at: str


class RotatedOut(CredentialOut):
    credential: str  # shown once: the runtime reads its sealed copy, nobody else


@router.get(
    "/assistant-credential",
    operation_id="get_assistant_credential",
    summary="The workspace's assistant key id (never its secret)",
)
def get_assistant_credential(context: Manager, db: DbSession) -> CredentialOut:
    found = workspace_credentials.key_of(db.connection(), context.workspace_id)
    if found is None:
        raise NotFoundError("no assistant credential")
    return CredentialOut(key_id=found.key_id, rotated_at=utc_iso(found.rotated_at))


@router.post(
    "/assistant-credential/rotations",
    status_code=status.HTTP_201_CREATED,
    operation_id="rotate_assistant_credential",
    summary="Replace the assistant credential; the old one stops working at once",
)
def rotate_assistant_credential(context: Manager, db: DbSession) -> RotatedOut:
    if not context.is_owner:  # decision 3: the owner rotates it
        raise ForbiddenError("only an owner rotates the assistant credential", "OWNER_ONLY")
    credential = workspace_credentials.issue(db.connection(), context.workspace_id)
    db.commit()
    found = workspace_credentials.key_of(db.connection(), context.workspace_id)
    return RotatedOut(
        key_id=found.key_id, rotated_at=utc_iso(found.rotated_at), credential=credential
    )
