# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the tenancy use cases need from storage. Records are whatever the adapter
stores, read by attribute; each adapter is fixed to one workspace when it is built."""

import uuid
from typing import Any, Protocol

from src.shared_kernel.domain.pagination import PageRequest
from src.tenancy.domain.project_term import ProjectTerm


class Places(Protocol):
    """Projects or environments of the workspace, looked up by the caller's reference."""

    def find(self, ref: str) -> Any | None: ...


class PlaceStore(Places, Protocol):
    """Writes commit; a slug already used there is a ConflictError."""

    def page(self, page: PageRequest, only: set[uuid.UUID] | None = None) -> list: ...

    def create(self, **fields) -> Any: ...

    def update(self, row, changes: dict) -> Any: ...

    def in_use(self, row) -> bool: ...

    def delete(self, row) -> None: ...


class Memberships(Protocol):
    """Who belongs to one workspace."""

    def of_user(self, user_id: int) -> Any | None: ...

    def set_view(self, member, view: str | None) -> None: ...


class Workspaces(Protocol):
    """Workspaces are read by member, never listed whole."""

    def find(self, ref: str) -> Any | None:
        """By id or slug, whatever its status."""
        ...

    def members(self, workspace_id: uuid.UUID) -> Memberships: ...

    def of_member(
        self, user_id: int, page: PageRequest, only: uuid.UUID | None = None
    ) -> list[tuple[Any, bool, str | None]]: ...

    def slug_taken(self, slug: str) -> bool: ...

    def create(
        self, slug: str, name: str, owner_id: int, term: ProjectTerm | None = None
    ) -> Any: ...

    def rename(self, row, name: str) -> Any: ...

    def save_settings(self, row, term: ProjectTerm | None, view: str | None) -> None: ...

    def set_locale(self, row, locale: str | None) -> None: ...


class Invitations(Protocol):
    """The invitations of one workspace."""

    def page(self, request: PageRequest) -> list: ...

    def find(self, ref: str) -> Any | None: ...

    def is_member(self, email: str) -> bool: ...

    def drop_expired(self, email: str) -> None: ...

    def create(self, **fields) -> Any: ...

    def delete(self, row) -> None: ...


class NewMembers(Protocol):
    """Joining one workspace: the member and its first role are kept in one commit."""

    def of_user(self, user_id: int) -> Any | None: ...

    def join(self, user_id: int) -> Any: ...

    def bind(self, member_id: int, role_id: uuid.UUID, project_id, environment_id) -> Any: ...

    def save(self) -> None: ...


class InvitationInbox(Protocol):
    """Invitations as the invitee meets them: by token, before belonging to anything."""

    def by_token(self, token: str) -> Any | None: ...

    def preview_names(self, row) -> tuple[str, str]:
        """(who invited, the role offered)."""
        ...

    def consume(self, row) -> bool:
        """True for only one of two concurrent accepts; not committed, the binding is."""
        ...

    def newcomers(self, workspace_id: uuid.UUID) -> NewMembers: ...
