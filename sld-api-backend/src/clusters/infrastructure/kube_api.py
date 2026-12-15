# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Calls to a cluster's API server without SSRF and without trusting the system CAs.

The server must resolve to public addresses unless the operator lists it in
SLD_KUBE_API_ALLOWLIST; the call goes to the address that was checked, TLS verified
against the cluster's own CA and host name, no redirect, no proxy, bounded bodies.
A cluster's own error text is shown (it is the tenant's cluster), cut short.
"""

import json
import tempfile
from types import TracebackType

import requests

from config.api import settings
from src.integrations.infrastructure.safe_http import PinnedSession, UnsafeEndpoint
from src.shared_kernel.domain.errors import (
    ForbiddenError,
    NotFoundError,
    UnavailableError,
    ValidationFailedError,
)

TIMEOUT = (5, 20)
MAX_BODY = 16 * 1024 * 1024


def trusted(host: str, port: int) -> bool:
    listed = set(settings.KUBE_API_ALLOWLIST)
    return host in listed or f"{host}:{port}" in listed


def _said(response: requests.Response) -> str:
    try:
        return str(response.json().get("message") or "")[:300]
    except ValueError:
        return ""


def _raise_for(response: requests.Response) -> None:
    code = response.status_code
    if code < 400:
        return
    said = _said(response)
    if code == 401:
        raise ForbiddenError("the cluster refused the token", "CLUSTER_UNAUTHORIZED")
    if code == 403:
        raise ForbiddenError(said or "the token may not do this", "CLUSTER_FORBIDDEN")
    if code == 404:
        raise NotFoundError(said or "not found in the cluster", "CLUSTER_NOT_FOUND")
    if code in (400, 409, 422):
        raise ValidationFailedError(said or "the cluster refused it", "CLUSTER_REFUSED")
    raise UnavailableError(f"the cluster answered {code}", "CLUSTER_ERROR")


class KubeApi:
    """One cluster for one request: `with KubeApi(...) as api: api.get(...)`."""

    def __init__(self, server: str, ca_cert: str, token: str) -> None:
        self._server, self._ca, self._token = server, ca_cert, token

    def __enter__(self) -> KubeApi:
        self._ca_file = tempfile.NamedTemporaryFile("w", suffix=".pem")  # noqa: SIM115
        self._ca_file.write(self._ca)
        self._ca_file.flush()
        try:
            self._session = PinnedSession(self._server, trusted)
        except UnsafeEndpoint as err:
            self._ca_file.close()
            raise ValidationFailedError(
                f"the cluster is not allowed: {err}", "CLUSTER_NOT_ALLOWED"
            ) from None
        self._session.verify = self._ca_file.name
        self._session.headers["Authorization"] = f"Bearer {self._token}"
        return self

    def __exit__(
        self, kind: type | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        self._session.close()
        self._ca_file.close()

    def _call(self, method: str, path: str, **kwargs) -> requests.Response:
        try:
            response = self._session.request(
                method, f"{self._server}{path}", timeout=TIMEOUT, stream=True, **kwargs
            )
            body = response.raw.read(MAX_BODY + 1, decode_content=True)
        except requests.exceptions.SSLError:
            raise UnavailableError(
                "the cluster's certificate does not match its CA", "CLUSTER_TLS"
            ) from None
        except requests.ConnectionError, requests.Timeout:
            raise UnavailableError("the cluster did not answer", "CLUSTER_UNREACHABLE") from None
        if len(body) > MAX_BODY:
            raise UnavailableError("the cluster's answer is too large", "CLUSTER_TOO_LARGE")
        response._content = body
        _raise_for(response)
        return response

    def get(self, path: str, params: dict | None = None) -> dict:
        return self._call("GET", path, params=params).json()

    def text(self, path: str, params: dict | None = None) -> str:
        return self._call("GET", path, params=params).text

    def patch(
        self, path: str, body: str | dict, content_type: str, params: dict | None = None
    ) -> dict:
        data = body if isinstance(body, str) else json.dumps(body)
        headers = {"Content-Type": content_type}
        return self._call("PATCH", path, data=data, headers=headers, params=params).json()

    def delete(self, path: str) -> dict:
        return self._call("DELETE", path).json()
