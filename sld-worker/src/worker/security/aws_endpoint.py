# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A custom AWS endpoint (LocalStack) is honoured only when the operator allows it.

The URL comes from the tenant's cloud account (AWS_ENDPOINT_URL), so on its own it
would point the worker, or the provider config SLD writes, wherever the tenant
likes (SSRF). The operator lists exact host:port values in
SLD_POWER_ENDPOINT_ALLOWLIST; it is empty by default, so nothing is honoured.
"""

import os
from urllib.parse import urlsplit

ALLOWLIST_ENV = "SLD_POWER_ENDPOINT_ALLOWLIST"
# Endpoint settings an AWS SDK honours from the environment.
TENANT_ENDPOINT_KEYS = ("AWS_ENDPOINT_URL", "AWS_IGNORE_CONFIGURED_ENDPOINT_URLS")


def allowed_endpoint(url: str | None) -> str | None:
    """`url` when its host:port is allowlisted, None when unset; PermissionError
    (ENDPOINT_NOT_ALLOWED) otherwise."""
    if not url:
        return None
    allowed = {e.strip() for e in os.getenv(ALLOWLIST_ENV, "").split(",")}
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or parsed.netloc not in allowed - {""}:
        raise PermissionError("ENDPOINT_NOT_ALLOWED")
    return url


def allowed_origin(url: str | None) -> str | None:
    """scheme://host:port of an allowed endpoint, rebuilt from the checked parts only
    (a path or query could carry anything); None when unset or not allowed."""
    try:
        checked = allowed_endpoint(url)
    except PermissionError:
        return None
    if checked is None:
        return None
    parsed = urlsplit(checked)
    return f"{parsed.scheme}://{parsed.netloc}"


def forced_endpoint_env(env: dict[str, str]) -> dict[str, str]:
    """`env` for an SDK-driven engine (boto3, the CDK CLI): every tenant endpoint
    setting dropped, then the checked origin put back as AWS_ENDPOINT_URL.

    A per-service AWS_ENDPOINT_URL_<SERVICE> or AWS_IGNORE_CONFIGURED_ENDPOINT_URLS
    would otherwise bypass the check; PermissionError when the URL is not allowed."""
    url = env.get("AWS_ENDPOINT_URL")
    allowed_endpoint(url)  # raises ENDPOINT_NOT_ALLOWED before anything runs
    kept = {k: v for k, v in env.items() if not k.startswith(TENANT_ENDPOINT_KEYS)}
    origin = allowed_origin(url)
    if origin:  # the environment beats any endpoint in an AWS config file
        return kept | {"AWS_ENDPOINT_URL": origin}
    return kept | {"AWS_IGNORE_CONFIGURED_ENDPOINT_URLS": "true"}  # nor one from a file
