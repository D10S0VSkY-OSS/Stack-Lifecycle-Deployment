# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The remote-state service (sld-remote-state) over HTTP: states and their locks."""

import requests

from config.api import settings
from src.shared.helpers.get_data import remote_state_headers
from src.shared_kernel.domain.errors import UnavailableError

TIMEOUT_SECONDS = 10


class HttpRemoteState:
    def read(self, state_key: str) -> dict | None:
        return self._call("get", f"terraform_state/{state_key}") or None

    def lock(self, state_key: str) -> dict:
        return self._call("put", f"terraform_lock/{state_key}", json={}) or {}

    def unlock(self, state_key: str) -> dict:
        return self._call("delete", f"terraform_lock/{state_key}", json={}) or {}

    def _call(self, method: str, path: str, **kwargs):
        try:
            response = requests.request(
                method,
                f"{settings.REMOTE_STATE}/{path}",
                headers=remote_state_headers(),
                timeout=TIMEOUT_SECONDS,
                **kwargs,
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as error:
            raise UnavailableError("the remote state did not answer", "REMOTE_STATE") from error
