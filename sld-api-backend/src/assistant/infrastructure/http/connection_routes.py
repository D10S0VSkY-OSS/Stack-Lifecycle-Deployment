# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HTTP edge of a person's own model connection; every call is about the caller alone."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from src.assistant.application.connection_dto import ConnectionIn, ConnectionOut
from src.assistant.application.connections import save_connection
from src.assistant.infrastructure.gateway_host import check_gateway
from src.assistant.infrastructure.sql_connections import SqlConnections
from src.shared.security import deps
from src.shared_kernel.infrastructure.http import error_responses

router = APIRouter(responses=error_responses(401, 403, 404))


@router.get("/connection", summary="Your model connection (never its secret)")
def get_model_connection(
    current_user=Depends(deps.get_current_active_user), db: Session = Depends(deps.get_db)
) -> ConnectionOut:
    return ConnectionOut.of(SqlConnections(db).get(int(current_user.id)))


@router.put(
    "/connection",
    summary="Connect your own model account; used only in your turns",
    responses=error_responses(422),
)
def save_model_connection(
    data: ConnectionIn,
    current_user=Depends(deps.get_current_active_user),
    db: Session = Depends(deps.get_db),
) -> ConnectionOut:
    saved = save_connection(SqlConnections(db), check_gateway, int(current_user.id), data)
    return ConnectionOut.of(saved)


@router.delete(
    "/connection", status_code=status.HTTP_204_NO_CONTENT, summary="Delete your model connection"
)
def delete_model_connection(
    current_user=Depends(deps.get_current_active_user), db: Session = Depends(deps.get_db)
) -> Response:
    SqlConnections(db).delete(int(current_user.id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
