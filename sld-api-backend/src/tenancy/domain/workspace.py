# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace rules: slugs, statuses and the request context every tenant use case gets."""

import re
import uuid
from dataclasses import dataclass
from typing import Protocol

from src.identity.domain.legacy_roles import holds_owner_role
from src.identity.domain.principal import Principal
from src.identity.domain.scope import binding_scope, request_scope
from src.shared_kernel.domain.errors import ValidationFailedError

ACTIVE = "active"
SUSPENDED = "suspended"
SLUG_MAX = 40
# v1's tenant keeps this slug; nobody else may take it (it is found by its pinned id).
RESERVED_SLUGS = frozenset({"default"})
_SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")


def slug_from(name: str) -> str:
    """Lower-case, dashes for anything else, trimmed to SLUG_MAX."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:SLUG_MAX].strip("-")
    return ensure_slug(slug)


def ensure_slug(slug: str) -> str:
    # A slug that parses as a uuid would shadow, or be shadowed by, a workspace id.
    if not _SLUG.match(slug) or parse_workspace_id(slug):
        raise ValidationFailedError(
            "slug must be 1-40 characters of a-z, 0-9 and inner dashes", "INVALID_SLUG"
        )
    return slug


def parse_workspace_id(ref: str) -> uuid.UUID | None:
    """{ws} in a path is the id or the slug; None means it is a slug."""
    try:
        return uuid.UUID(ref)
    except ValueError:
        return None


# (project, environment) a binding reaches; None in a slot = every one of them.
Place = tuple[uuid.UUID | None, uuid.UUID | None]


class Access(Protocol):
    """The caller's rights in one workspace; scopes are paths (identity/domain/scope.py)."""

    def allows(self, permission: str, scope: str) -> bool: ...

    def allows_somewhere(self, permission: str) -> bool: ...

    def projects_with(self, permission: str) -> set[uuid.UUID]: ...

    def places_with(self, permission: str) -> set[Place]: ...


@dataclass(frozen=True)
class WorkspaceContext:
    """Resolved once per request from the path and the caller, then passed down."""

    workspace_id: uuid.UUID
    slug: str
    principal: Principal
    is_owner: bool
    access: Access

    def allows(self, permission: str, project_id=None, environment_id=None) -> bool:
        """For an action on the workspace, or on one project / environment of it."""
        scope = request_scope(self.workspace_id, project_id, environment_id)
        return self.access.allows(permission, scope)

    def holds_over(self, permission: str, project_id=None, environment_id=None) -> bool:
        """Holds permission over a whole binding scope (`*` = every): what it may grant."""
        scope = binding_scope(self.workspace_id, project_id, environment_id)
        return self.access.allows(permission, scope)

    def allows_somewhere(self, permission: str) -> bool:
        return self.access.allows_somewhere(permission)

    def visible_projects(self, permission: str) -> set[uuid.UUID] | None:
        """None: every project; otherwise the ids the caller's bindings reach."""
        return None if self.allows(permission) else self.access.projects_with(permission)

    def visible_places(self, permission: str) -> set[Place] | None:
        """For rows that have an environment: None = every one; else the places reached,
        environment-only bindings included (projects_with leaves those out)."""
        return None if self.allows(permission) else self.access.places_with(permission)

    def reached_projects(self, permission: str) -> set[uuid.UUID] | None:
        """Projects holding a reached place (design 3.2: any binding shows its project)."""
        places = self.visible_places(permission)
        if places is None or any(project is None for project, _ in places):
            return None
        return {project for project, _ in places}


def is_legacy_owner(roles, admin_role_keys: set[str], custom_keys=frozenset()) -> bool:
    """v1's is_master: owner, or a custom role with the admin capability."""
    held = set(roles or [])
    return holds_owner_role(held, custom_keys) or bool(held & admin_role_keys)
