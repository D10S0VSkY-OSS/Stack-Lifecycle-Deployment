# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Fail-closed guard: outside the declared public list, no valid credential, no entry."""

import json
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.routing import compile_path
from starlette.types import ASGIApp, Receive, Scope, Send

from src.identity.domain.principal import Principal
from src.identity.infrastructure.credentials import resolve_principal
from src.shared_kernel.infrastructure.http import error_body, request_id_of

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class PublicRoute:
    method: str
    path: str
    reason: str


class PublicSurface:
    """Closed list of (method, path template) relative to the app, each with its reason."""

    def __init__(self, routes: Iterable[PublicRoute]) -> None:
        self.routes = tuple(routes)
        self._compiled = tuple((r.method.upper(), compile_path(r.path)[0]) for r in self.routes)

    @classmethod
    def declare(cls, entries: dict[tuple[str, str], str]) -> PublicSurface:
        return cls(PublicRoute(method, path, why) for (method, path), why in entries.items())

    def allows(self, method: str, path: str) -> bool:
        if method.upper() == "OPTIONS":
            return True
        lookup = "GET" if method.upper() == "HEAD" else method.upper()
        return any(m == lookup and rx.match(path) for m, rx in self._compiled)


class DelegatedSurface(Protocol):
    """Bearers that act for another user (sld-mcp's), on a closed list of routes."""

    def handles(self, token: str) -> bool: ...

    def allows(self, method: str, path: str) -> bool: ...

    def resolve(self, db: Session, token: str, headers: Headers) -> Principal | None: ...


def bearer_token(headers: Headers) -> str:
    scheme, _, token = headers.get("authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


class FailClosedGuard:
    """Resolves the caller before any route runs; unknown callers never reach a router.

    The principal is left in scope state for the routes. Permission checks stay in the
    route signatures (requires); this only makes forgetting authentication impossible.
    """

    def __init__(
        self,
        app: ASGIApp,
        public: PublicSurface,
        session_factory: Callable[[], Session],
        delegated: DelegatedSurface | None = None,
    ) -> None:
        self._app = app
        self._public = public
        self._sessions = session_factory
        self._delegated = delegated

    def _delegated_elsewhere(self, token: str, scope: Scope) -> bool:
        """A delegated bearer outside its closed list of reads."""
        found = self._delegated
        path = _app_path(scope)
        return bool(found and found.handles(token) and not found.allows(scope["method"], path))

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self._public.allows(scope["method"], _app_path(scope)):
            await self._app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        token = bearer_token(headers)
        if self._delegated_elsewhere(token, scope):
            await _reject(send, 403, "PERMISSION_DENIED", "a delegated call only reads", headers)
            return
        try:
            principal = await run_in_threadpool(self._resolve, token, headers)
        except DBAPIError:
            log.exception("guard: credential lookup failed")
            await _reject(send, 503, "UNAVAILABLE", "service unavailable, try again", headers)
            return
        if principal is None:
            await _reject(send, 401, "UNAUTHENTICATED", "authentication required", headers)
            return
        scope.setdefault("state", {})["principal"] = principal
        await self._app(scope, receive, send)

    def _resolve(self, token: str, headers: Headers) -> Principal | None:
        session = self._sessions()
        try:
            if self._delegated and self._delegated.handles(token):
                return self._delegated.resolve(session, token, headers)
            return resolve_principal(session, token)
        finally:
            session.close()


def _app_path(scope: Scope) -> str:
    """Path inside this app: a mount (/api/v2) leaves its prefix in root_path."""
    path, root = scope["path"], scope.get("root_path", "")
    return path[len(root) :] if root and path.startswith(root) else path


async def _reject(send: Send, status: int, code: str, message: str, headers: Headers) -> None:
    body = json.dumps(error_body(status, code, message, request_id_of(headers))).encode()
    response_headers = [(b"content-type", b"application/json")]
    if status == 401:
        response_headers.append((b"www-authenticate", b"Bearer"))
    await send({"type": "http.response.start", "status": status, "headers": response_headers})
    await send({"type": "http.response.body", "body": body})
