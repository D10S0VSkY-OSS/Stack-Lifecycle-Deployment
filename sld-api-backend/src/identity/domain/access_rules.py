# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The rules every role, binding, invitation and key change obeys (from devportal).

The actor needs the permission, nobody grants what they lack, `*` is reserved to
owners, system roles stay as they are and a workspace keeps an owner.
"""

from collections.abc import Callable, Iterable

from src.identity.domain.permissions import CATALOGUE, FULL_ACCESS
from src.shared_kernel.domain.errors import (
    ConflictError,
    ForbiddenError,
    ValidationFailedError,
)


def assert_permissions_valid(permissions: Iterable[str]) -> list[str]:
    """Only catalogue entries; `*` is the owner flag, never a role permission."""
    wanted = sorted(set(permissions))
    if FULL_ACCESS in wanted:
        raise ValidationFailedError("'*' is reserved to owners", "FULL_ACCESS_NOT_ASSIGNABLE")
    unknown = next((p for p in wanted if p not in CATALOGUE), None)
    if unknown is not None:
        raise ValidationFailedError(f"unknown permission {unknown}", "INVALID_PERMISSION")
    return wanted


def assert_can_grant(permissions: Iterable[str], holds: Callable[[str], bool]) -> None:
    """holds(p): the actor holds p where the grant applies (or wider)."""
    missing = next((p for p in sorted(permissions) if not holds(p)), None)
    if missing is not None:
        raise ForbiddenError(f"you cannot grant {missing}", "PRIVILEGE_ESCALATION")


def assert_owner_grant(actor_is_owner: bool) -> None:
    if not actor_is_owner:
        raise ForbiddenError("only owners make owners", "PRIVILEGE_ESCALATION")


def assert_mutable(is_system: bool) -> None:
    if is_system:
        raise ForbiddenError("system roles cannot be changed", "SYSTEM_ROLE_IMMUTABLE")


def assert_keeps_an_owner(owners: int, leaving_is_owner: bool) -> None:
    if leaving_is_owner and owners <= 1:
        raise ConflictError("a workspace keeps at least one owner", "LAST_OWNER")
