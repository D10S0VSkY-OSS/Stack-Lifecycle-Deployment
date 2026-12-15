# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Client of the SLD remote-state service (terraform http backend + outputs)."""

import base64
import json
import os
import urllib.error
import urllib.request
from typing import Any

_TIMEOUT = 30


def base_url() -> str:
    # Configurable: the k8s Service name differs from the old docker-compose hostname.
    return (os.getenv("SLD_REMOTE_STATE") or "http://remote-state:8080").rstrip("/")


def token(state_token: str = "") -> str:
    """The job's own token (opens only its state key); the shared one only for payloads
    from an API that does not mint them. When set, the service requires Basic auth."""
    return state_token or (os.getenv("SLD_REMOTE_STATE_TOKEN") or "").strip()


def state_url(state_key: str) -> str:
    return f"{base_url()}/terraform_state/{state_key}"


def _request(
    state_key: str, data: bytes | None = None, state_token: str = ""
) -> urllib.request.Request:
    request = urllib.request.Request(state_url(state_key), data=data)
    secret = token(state_token)
    if secret:
        basic = base64.b64encode(f"sld:{secret}".encode()).decode()
        request.add_header("Authorization", f"Basic {basic}")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    return request


def state_has_resources(state_key: str, state_token: str = "") -> bool:
    """True if the state exists and manages resources. On any doubt (unreachable,
    unparseable) True: safer to NOT inject import blocks than to double-import."""
    try:
        with urllib.request.urlopen(
            _request(state_key, state_token=state_token), timeout=15
        ) as resp:
            body = resp.read()
        state = json.loads(body) if body else {}
        return bool(state and state.get("resources"))
    except urllib.error.HTTPError as err:
        return err.code != 404  # 404: no state yet -> first binding apply
    except Exception:
        return True


def publish_outputs(
    state_key: str, iac_type: str, outputs: dict[str, Any], state_token: str = ""
) -> None:
    """Store outputs of engines whose state SLD does not hold. Same shape as a
    terraform state's "outputs", so /deploy/output works unchanged."""
    document = {"sld_engine": iac_type, "outputs": {k: {"value": v} for k, v in outputs.items()}}
    request = _request(state_key, json.dumps(document).encode(), state_token)
    with urllib.request.urlopen(request, timeout=_TIMEOUT):
        pass


def read_state(state_key: str, state_token: str = "") -> dict:
    """The deployment's state; {} when there is none yet (404). Other errors raise."""
    try:
        with urllib.request.urlopen(
            _request(state_key, state_token=state_token), timeout=_TIMEOUT
        ) as resp:
            body = resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return {}
        raise
    return json.loads(body) if body else {}
