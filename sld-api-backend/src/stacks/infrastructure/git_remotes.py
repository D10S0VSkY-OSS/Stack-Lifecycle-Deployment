# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which repository URLs the API reads with git, and how: one rule per scheme.

https follows git discovery (git_hosts): github.com, gitlab.com or a GitLab
integration's host, no credentials in the URL, every address public and the checked
one pinned into git; the workspace's token goes only to its integration's origin, as
a header. git:// is the operator's call: only hosts in SLD_GIT_TRUSTED_HOSTS (empty by
default; the local examples server in dev). Anything else (ssh, file, ext::) is refused.
"""

import base64
import re
import urllib.parse
from collections.abc import Callable

from config.api import settings
from src.integrations.infrastructure.safe_http import UnsafeEndpoint, public_address
from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError
from src.stacks.application.stack_repo import provider_of
from src.stacks.infrastructure import git_hosts
from src.stacks.infrastructure.git_cli import Remote

# Integrations of a provider for this caller: [] when it may not use their tokens.
Integrations = Callable[[str], list]
AUTH_USERS = {"github": "x-access-token", "gitlab": "oauth2"}


DEFAULT_PORTS = {"https": 443, "git": 9418}
HOST = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")
PATH = re.compile(r"^/[A-Za-z0-9._/-]+$")


def normalised(url: str) -> tuple[str, int, str]:
    """(host, port, the URL git is given): rebuilt from the parsed parts, so the name
    git resolves is the one checked and pinned. No userinfo, query or fragment, no
    trailing dot, lowercase DNS names only, the port always explicit."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    try:
        port = parts.port or DEFAULT_PORTS[parts.scheme]
    except ValueError:
        raise ValidationFailedError("the repository URL has a bad port", "BAD_URL") from None
    if "@" in parts.netloc or parts.query or parts.fragment or parts.netloc != parts.netloc.lower():
        raise ValidationFailedError("the repository URL must be scheme://host/path", "BAD_URL")
    if not HOST.match(host) or not PATH.match(parts.path) or ".." in parts.path:
        raise ValidationFailedError("the repository URL has a bad host or path", "BAD_URL")
    return host, port, f"{parts.scheme}://{host}:{port}{parts.path}"


def _https(url: str, integrations: Integrations) -> Remote:
    host_name, port, rebuilt = normalised(url)
    # GitLab redirects the address the browser shows to its .git, and git follows none.
    rebuilt = rebuilt.rstrip("/").removesuffix(".git") + ".git"
    provider = provider_of(host_name)
    host = git_hosts.resolve_host(provider, rebuilt, integrations(provider))
    try:
        address = public_address(host_name, port)
    except UnsafeEndpoint as error:
        raise ForbiddenError(f"{host_name} is not reachable safely", "UNSAFE_HOST") from error
    pinned = f"[{address}]" if ":" in address else address
    config = {"http.curloptResolve": f"{host_name}:{port}:{pinned}"}
    if host.token:
        basic = base64.b64encode(f"{AUTH_USERS[provider]}:{host.token}".encode()).decode()
        config["http.extraHeader"] = f"Authorization: Basic {basic}"
    return Remote(rebuilt, "https", config)


def _git_daemon(url: str, _integrations: Integrations) -> Remote:
    host, _port, rebuilt = normalised(url)
    if host not in settings.GIT_TRUSTED_HOSTS:
        raise ForbiddenError(f"git://{host} is not a trusted git host", "UNSAFE_HOST")
    return Remote(rebuilt, "git")


RULES: dict[str, Callable[[str, Integrations], Remote]] = {
    "https": _https,
    "git": _git_daemon,
}


def admit(url: str, integrations: Integrations) -> Remote:
    rule = RULES.get(urllib.parse.urlsplit(url).scheme)
    if rule is None:
        raise ValidationFailedError("the repository must be an https:// or git:// URL", "BAD_URL")
    return rule(url, integrations)
