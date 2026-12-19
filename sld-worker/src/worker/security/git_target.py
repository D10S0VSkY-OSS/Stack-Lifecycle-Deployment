# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where the worker's git may go, checked again at run time.

The API checked the stack's URL when it was saved, but DNS may answer differently now,
and its submodules were never checked. So every remote is checked here:
- https: every address public; the checked one is pinned into git (http.curloptResolve),
  so a second DNS answer cannot send git elsewhere.
- git://: only hosts the operator lists in SLD_GIT_TRUSTED_HOSTS.
Anything else (ssh, file, ext::) is refused.
"""

import os
import socket
from urllib.parse import urlsplit

from src.worker.security.kube_target import public

# Read once, at import: during a run os.environ also holds the tenant's variables.
TRUSTED_HOSTS = frozenset(
    h.strip().lower() for h in os.getenv("SLD_GIT_TRUSTED_HOSTS", "").split(",") if h.strip()
)


class GitRefused(ValueError):
    """A remote the worker will not reach; the message names the host only."""


def pin(url: str) -> str | None:
    """The curloptResolve entry for an https remote; None for a trusted git:// host."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().rstrip(".")
    if parts.scheme == "git" and host in TRUSTED_HOSTS:
        return None
    if parts.scheme != "https" or not host:
        raise GitRefused(f"{host or url.split(':')[0]} is not an https or trusted git:// remote")
    try:
        port = parts.port or 443
        addresses = [i[4][0] for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)]
    except ValueError, OSError:
        raise GitRefused(f"{host} does not resolve") from None
    if not addresses or not all(map(public, addresses)):
        raise GitRefused(f"{host} does not resolve to public addresses only")
    shown = f"[{addresses[0]}]" if ":" in addresses[0] else addresses[0]
    return f"{host}:{port}:{shown}"


def git_env(urls: list[str]) -> dict[str, str]:
    """git's environment for these remotes: no redirects, no other protocol, hosts pinned."""
    entries = [("http.followRedirects", "false")]
    entries += [("http.curloptResolve", p) for p in map(pin, urls) if p]
    env = {"GIT_ALLOW_PROTOCOL": "https:git", "GIT_CONFIG_COUNT": str(len(entries))}
    for i, (key, value) in enumerate(entries):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
    return env
