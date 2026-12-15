# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The one way a v2 route reaches a git host with the workspace's integration token."""

from types import SimpleNamespace

from src.integrations.infrastructure.sql_integrations import SqlIntegrations, opened
from src.shared_kernel.domain.errors import ForbiddenError
from src.stacks.infrastructure import git_hosts
from src.tenancy.domain.workspace import WorkspaceContext


def host_for(db, context: WorkspaceContext, provider: str, url: str | None):
    """A GitHost carrying the workspace's token: only for who reads integrations."""
    if not context.allows("integrations:read"):
        raise ForbiddenError("missing permission integrations:read", "PERMISSION_DENIED")
    rows = SqlIntegrations(db, context.workspace_id).of_provider(provider)
    tokens = [SimpleNamespace(base_url=r.base_url, token=opened(r)["token"]) for r in rows]
    return git_hosts.resolve_host(provider, url, tokens)


def public_github():
    """api.github.com without any token, for public data such as engine releases."""
    return git_hosts.resolve_host("github", None, [])


def integrations_of(db, context: WorkspaceContext):
    """provider -> the workspace's integrations with tokens opened; none for a caller
    who may not read integrations (then only public repositories can be read)."""

    def of(provider: str) -> list:
        if not context.allows("integrations:read"):
            return []
        rows = SqlIntegrations(db, context.workspace_id).of_provider(provider)
        return [SimpleNamespace(base_url=r.base_url, token=opened(r)["token"]) for r in rows]

    return of
