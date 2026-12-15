# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A caller's Access in one workspace: the user's bindings, capped by the key's role."""

import uuid
from dataclasses import dataclass

from src.identity.domain.scope import request_scope
from src.identity.infrastructure.authz.policy import WorkspacePolicy


@dataclass(frozen=True)
class MemberAccess:
    policy: WorkspacePolicy
    user_id: int
    key_role_id: uuid.UUID | None = None  # a v2 API key: never more than its role

    def _key_allows(self, permission: str, scope: str) -> bool:
        if self.key_role_id is None:
            return True
        return self.policy.role_allows(self.key_role_id, scope, permission)

    def allows(self, permission: str, scope: str) -> bool:
        user = self.policy.allows(self.user_id, scope, permission)
        return user and self._key_allows(permission, scope)

    def allows_somewhere(self, permission: str) -> bool:
        anywhere = request_scope(self.policy.workspace_id)
        user = self.policy.allows_somewhere(self.user_id, permission)
        return user and self._key_allows(permission, anywhere)

    def projects_with(self, permission: str) -> set[uuid.UUID]:
        if not self._key_allows(permission, request_scope(self.policy.workspace_id)):
            return set()
        return self.policy.projects_with(self.user_id, permission)

    def places_with(self, permission: str) -> set[tuple]:
        if not self._key_allows(permission, request_scope(self.policy.workspace_id)):
            return set()
        return self.policy.places_with(self.user_id, permission)
