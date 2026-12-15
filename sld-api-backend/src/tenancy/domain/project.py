# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Projects and environments: slugs, and how a legacy squad or environment name becomes one."""

import hashlib
from collections.abc import Iterable

from src.shared_kernel.domain.errors import ValidationFailedError
from src.tenancy.domain.workspace import SLUG_MAX, slug_from

ALL_SQUADS = "*"  # v1 for "every squad": workspace-wide, never a project
_SUFFIX = 9  # "-" + 8 hex characters


def _digest(name: str) -> str:
    return hashlib.sha256(name.encode()).hexdigest()[:8]


def legacy_slug(name: str, taken: Iterable[str] = ()) -> str:
    """Slug for a squad or environment name, unique among taken.

    A name with no usable characters, or one that sanitises to a slug already taken
    ("Team A" and "team-a"), gets a stable hash suffix instead of failing or merging.
    """
    try:
        slug = slug_from(name)
    except ValidationFailedError:
        return f"legacy-{_digest(name)}"
    if slug in set(taken):
        return f"{slug[: SLUG_MAX - _SUFFIX].rstrip('-')}-{_digest(name)}"
    return slug


def squad_names(value) -> list[str]:
    """Project-worthy squads of a column value: a string or a JSON list, "*" and blanks out."""
    names = value if isinstance(value, list) else [value]
    return [str(n) for n in names if isinstance(n, str) and n.strip() and n != ALL_SQUADS]


CURSOR_SEPARATOR = "/"  # slugs never hold one


def environment_cursor(environment) -> str:
    """One slug can be shared and in several projects: the id breaks the tie."""
    return f"{environment.slug}{CURSOR_SEPARATOR}{environment.id}"
