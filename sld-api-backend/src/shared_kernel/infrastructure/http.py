# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""HTTP plumbing shared by every v2 context: DB session and the error envelope."""

import logging
import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.shared_kernel.domain.errors import (
    ConflictError,
    DomainError,
    ForbiddenError,
    NotFoundError,
    UnauthenticatedError,
    UnavailableError,
    ValidationFailedError,
)

log = logging.getLogger(__name__)

STATUS_OF: dict[type[DomainError], int] = {
    UnauthenticatedError: 401,
    NotFoundError: 404,
    ForbiddenError: 403,
    ConflictError: 409,
    ValidationFailedError: 422,
    UnavailableError: 503,
}


def status_of(error: DomainError) -> int:
    return next((STATUS_OF[k] for k in type(error).__mro__ if k in STATUS_OF), 400)


def db_session(request: Request) -> Iterator[Session]:
    """One session per request, from the factory the app was built with."""
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(db_session)]


class ErrorDetail(BaseModel):
    code: str
    message: str
    status: int
    request_id: str
    fields: list[dict] | None = None


class ErrorOut(BaseModel):
    error: ErrorDetail
    detail: str


def request_id_of(headers) -> str:
    return headers.get("x-request-id") or uuid.uuid4().hex


def error_body(status: int, code: str, message: str, request_id: str) -> dict:
    """The one error shape; detail repeats the message for older clients."""
    error = {"code": code, "message": message, "status": status, "request_id": request_id}
    return {"error": error, "detail": message}


def error_responses(*statuses: int) -> dict[int, dict]:
    """OpenAPI responses entry documenting the error envelope for these statuses."""
    return {status: {"model": ErrorOut} for status in statuses}


async def _invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    # FastAPI echoes each error's input, which can be a whole body with a secret in it.
    fields = [{k: v for k, v in e.items() if k not in ("input", "ctx")} for e in error.errors()]
    body = error_body(
        422, "INVALID_REQUEST", "the request is not valid", request_id_of(request.headers)
    )
    body["error"]["fields"] = jsonable_encoder(fields)
    return JSONResponse(body, status_code=422)


async def _domain_error(request: Request, error: DomainError) -> JSONResponse:
    status = status_of(error)
    body = error_body(status, error.code, error.message, request_id_of(request.headers))
    return JSONResponse(body, status_code=status)


async def _database_down(request: Request, error: DBAPIError) -> JSONResponse:
    """A database failure never turns into an answer: fail closed with 503."""
    log.exception("database error on %s", request.url.path, exc_info=error)
    body = error_body(
        503, "UNAVAILABLE", "service unavailable, try again", request_id_of(request.headers)
    )
    return JSONResponse(body, status_code=503)


# Plain HTTP errors (shared v1 helpers, Starlette): their status names the code unless
# the detail starts with one ("POLICY_DENIED: ..."), as OPA admission's do.
CODE_OF_STATUS = {
    400: "BAD_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    429: "TOO_MANY_REQUESTS",
    503: "UNAVAILABLE",
}


def _code_of(status: int, message: str) -> str:
    head = message.split(":", 1)[0]
    if head.isupper() and head.replace("_", "").isalpha():
        return head
    return CODE_OF_STATUS.get(status, "ERROR")


async def _http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
    message = error.detail if isinstance(error.detail, str) else "request refused"
    status = error.status_code
    body = error_body(status, _code_of(status, message), message, request_id_of(request.headers))
    return JSONResponse(body, status_code=status, headers=getattr(error, "headers", None))


def install_error_mapping(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(DBAPIError, _database_down)
