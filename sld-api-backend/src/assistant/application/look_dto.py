# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""DTO of the companion's look; the avatar is checked here, at the edge."""

from __future__ import annotations

from pydantic import BaseModel

from src.assistant.domain.look import DEFAULT_AVATAR, Avatar, Look


class LookIo(BaseModel):
    avatar: Avatar = DEFAULT_AVATAR

    @classmethod
    def of(cls, look: Look) -> LookIo:
        return cls(avatar=look.avatar)

    def look(self) -> Look:
        return Look(self.avatar)
