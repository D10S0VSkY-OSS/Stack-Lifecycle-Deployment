# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the identity use cases need from storage, always inside one workspace (but for
the CLI sign-in, which has none yet). Records are read by attribute."""

import uuid
from typing import Any, Protocol

from src.shared_kernel.domain.pagination import PageRequest


class Roles(Protocol):
    def find(self, ref: str) -> Any | None:
        """By id or key."""
        ...

    def page(self, request: PageRequest) -> list: ...

    def create(self, **fields) -> Any: ...

    def update(self, row, changes: dict) -> Any: ...

    def in_use(self, role_id: uuid.UUID) -> bool:
        """Bound to a member, offered by a pending invitation or capping a live key."""
        ...

    def delete(self, row) -> None: ...


class Members(Protocol):
    def page(self, request: PageRequest) -> list[tuple[Any, Any]]: ...

    def find(self, member_id: str) -> tuple[Any, Any] | None:
        """(member, its user)."""
        ...

    def owners(self) -> int: ...

    def bindings(self, member_ids: list[int]) -> dict[int, list[tuple[Any, str]]]:
        """Each member's role bindings, with the role's key."""
        ...

    def binding(self, member_id: int, binding_id: str) -> Any | None: ...

    def bind(self, member_id: int, role_id: uuid.UUID, project_id, environment_id) -> Any: ...

    def delete(self, row) -> None:
        """A member or one of its bindings."""
        ...

    def save(self) -> None: ...


class ApiKeys(Protocol):
    def page(self, request: PageRequest) -> list: ...

    def find(self, ref: str) -> Any | None: ...

    def mint(self, user_id: int, name: str, role_id) -> tuple[Any, str]:
        """The key and its secret, which is never readable again."""
        ...

    def rotate(self, row) -> str: ...

    def revoke(self, row) -> None: ...


class CliGrants(Protocol):
    """Pending CLI sign-ins, kept by the hashes of their codes."""

    def add(self, **fields) -> None: ...

    def by_device_code(self, code: str) -> Any | None: ...

    def by_user_code(self, code: str) -> Any | None: ...

    def save(self) -> None: ...

    def move(self, row, start: str, end: str, user_id: int | None = None) -> bool:
        """True only for the one caller that made the change."""
        ...

    def claim(self, row) -> bool: ...
