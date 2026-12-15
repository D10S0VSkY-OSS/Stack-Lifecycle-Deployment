# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How the companion (the Kiboop) looks to each user: one of the four OpenDots avatars."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, get_args

Avatar = Literal["blue", "mint", "orange", "purple"]
AVATARS: tuple[str, ...] = get_args(Avatar)
DEFAULT_AVATAR: Avatar = "blue"
THEME_COLOUR = "theme"
"""What the retired `color` column holds for new rows (it is NOT NULL)."""


@dataclass(frozen=True)
class Look:
    avatar: Avatar = DEFAULT_AVATAR


def look_of(stored: str | None) -> Look:
    """A saved value; older rows hold a retired mascot body and read as the default."""
    return Look(stored) if stored in AVATARS else Look()  # type: ignore[arg-type]


class LookStore(Protocol):
    def get(self, user_id: int) -> Look:
        """The user's look, or the default if they never changed it."""
        ...

    def put(self, user_id: int, look: Look) -> None: ...
