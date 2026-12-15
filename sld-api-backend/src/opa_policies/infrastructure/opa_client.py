# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""OPA's REST API (sidecar, SLD_OPA_URL). Every failure to talk is PolicyUnavailableError.

SLD_OPA_TIMEOUT (2 s) bounds every call; OPA cancels an evaluation whose client
went away (checked: a runaway rule stops using CPU once the call times out), so
one workspace's slow Rego costs others at most that long per decision. A shared
OPA is the self-hosted default; in SaaS, one OPA per tenant (or per tier) is the
path when one workspace's load starts to show.
"""

import os

import httpx

from src.opa_policies.domain.verdict import Module, PolicyUnavailableError
from src.shared_kernel.domain.errors import ValidationFailedError


class OpaClient:
    def __init__(self, url: str, timeout: float = 2.0, client: httpx.Client | None = None):
        self._client = client or httpx.Client(base_url=url.rstrip("/"), timeout=timeout)

    def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            return self._client.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise PolicyUnavailableError("the policy engine does not answer") from error

    def push(self, module: Module) -> None:
        answer = self._call(
            "PUT",
            f"/v1/policies/{module.module_id}",
            content=module.rego,
            headers={"Content-Type": "text/plain"},
        )
        if answer.status_code == 400:
            raise ValidationFailedError(_compile_error(answer), code="REGO_INVALID")
        _expect_ok(answer)

    def remove(self, module_id: str) -> None:
        answer = self._call("DELETE", f"/v1/policies/{module_id}")
        if answer.status_code != 404:
            _expect_ok(answer)

    def module_ids(self, prefix: str) -> list[str]:
        answer = self._call("GET", "/v1/policies")
        _expect_ok(answer)
        found = (item.get("id", "") for item in answer.json().get("result") or [])
        return [module_id for module_id in found if module_id.startswith(prefix)]

    def query(self, path: str, document: dict | None) -> object:
        answer = self._call("POST", f"/v1/data/{path.replace('.', '/')}", json={"input": document})
        _expect_ok(answer)
        return answer.json().get("result")


def _expect_ok(answer: httpx.Response) -> None:
    if answer.status_code >= 300:
        raise PolicyUnavailableError(f"the policy engine answered {answer.status_code}")


def _compile_error(answer: httpx.Response) -> str:
    errors = answer.json().get("errors") or []
    lines = (f"line {e.get('location', {}).get('row', '?')}: {e.get('message')}" for e in errors)
    return "; ".join(lines) or "the policy does not compile"


def opa_from_env() -> OpaClient | None:
    """None when SLD_OPA_URL is unset: then no workspace may enable a policy."""
    url = os.getenv("SLD_OPA_URL", "")
    return OpaClient(url, float(os.getenv("SLD_OPA_TIMEOUT", "2"))) if url else None
