# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A user's own WorkspaceContext when nobody is signed in: a job acts with exactly the
rights its user holds now, never more."""

from src.identity.domain.principal import Principal
from src.identity.infrastructure.authz.member_access import MemberAccess
from src.tenancy.domain.workspace import WorkspaceContext


def context_of(workspace_id, policy, user) -> WorkspaceContext:
    return WorkspaceContext(
        workspace_id=workspace_id,
        slug="",
        principal=Principal(user_id=user.id, username=user.username, email=user.email),
        is_owner=False,
        access=MemberAccess(policy, user.id),
    )
