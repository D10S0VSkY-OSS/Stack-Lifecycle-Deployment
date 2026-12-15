# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which stored integration may lend its token to clone a repository: one of the same
host, open to the project's squad. Anything else and the token never leaves."""

from urllib.parse import urlparse

_DEFAULT_HOSTS = {"github": "github.com", "gitlab": "gitlab.com"}


def host_of(url: str | None) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def lends_token(integration, repo_host: str, squad: str) -> bool:
    if integration.provider not in _DEFAULT_HOSTS:
        return False
    scope = integration.squad or []
    if "*" not in scope and squad not in scope:
        return False
    host = host_of(integration.base_url) or _DEFAULT_HOSTS[integration.provider]
    return host == repo_host
