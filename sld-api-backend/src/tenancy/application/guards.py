# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Checks every v2 use case makes: a permission where the row lives, a row in reach."""

from src.shared_kernel.domain.errors import ForbiddenError, NotFoundError


def require(context, permission: str, project_id=None, environment_id=None) -> None:
    if not context.allows(permission, project_id, environment_id):
        raise ForbiddenError(f"missing permission {permission}", "PERMISSION_DENIED")


def found(repo, row_id: str, what: str):
    """The row from a repository already narrowed to the caller's reach, or 404."""
    row = repo.find(row_id)
    if row is None:
        raise NotFoundError(f"no such {what}")
    return row
