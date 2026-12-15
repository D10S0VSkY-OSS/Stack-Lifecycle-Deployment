# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A gateway URL is typed by a person and called by the server: like an integration's base
URL it must be public https, unless the operator lists the host in
SLD_ASSISTANT_GATEWAY_ALLOWLIST (a LiteLLM on the private network, over http too)."""

from urllib.parse import urlsplit

from config.api import settings
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, public_address
from src.shared_kernel.domain.errors import ValidationFailedError

PORTS = {"http": 80, "https": 443}


def check_gateway(base_url: str) -> None:
    """Run when it is saved and again before each turn.

    shortcut: the CLI resolves the name again, so a DNS answer that changes in between is
    not caught; block private ranges at the network if untrusted people use the install."""
    parts = urlsplit(base_url)
    host, port = (parts.hostname or "").rstrip("."), parts.port or PORTS[parts.scheme]
    listed = settings.ASSISTANT_GATEWAY_ALLOWLIST
    trusted = host in listed or f"{host}:{port}" in listed
    try:
        if parts.scheme != "https" and not trusted:
            raise UnsafeEndpoint("plain http needs a host the operator allows")
        public_address(host, port, trusted)
    except UnsafeEndpoint as error:
        raise ValidationFailedError(
            f"the gateway is not allowed: {error}", "GATEWAY_NOT_ALLOWED"
        ) from None
