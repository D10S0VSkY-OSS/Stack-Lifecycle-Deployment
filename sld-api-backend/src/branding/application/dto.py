# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of the workspace branding API."""

import re
from dataclasses import asdict, fields
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from src.branding.domain.look import DEFAULT_PRESET, FONTS, PLATFORM_NAME_MAX, PRESET_SURFACES, Look
from src.shared_kernel.domain.clock import utc_iso

_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _hex(value: str) -> str:
    if not _HEX.match(value):
        raise ValueError("colours are #RRGGBB")
    return value.upper()


def _one_of(allowed):
    def check(value: str) -> str:
        if value not in allowed:
            raise ValueError(f"must be one of {', '.join(sorted(allowed))}")
        return value

    return AfterValidator(check)


Hex = Annotated[str, AfterValidator(_hex)]


class BrandingIn(BaseModel):
    """The whole look; a field left out goes back to the preset's own. The logo has its route."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    preset: Annotated[str, _one_of(PRESET_SURFACES)] = DEFAULT_PRESET
    platform_name: str | None = Field(default=None, min_length=1, max_length=PLATFORM_NAME_MAX)
    primary: Hex | None = None
    accent: Hex | None = None
    background: Hex | None = None
    text: Hex | None = None
    font: Annotated[str, _one_of(FONTS)] | None = None
    sidebar_top: Hex | None = None
    sidebar_bottom: Hex | None = None

    @model_validator(mode="after")
    def _both_stops_or_none(self) -> BrandingIn:
        if (self.sidebar_top is None) != (self.sidebar_bottom is None):
            raise ValueError("the sidebar gradient needs both stops, or neither")
        return self

    def look(self) -> Look:
        return Look(**self.model_dump())


class BrandingOut(BaseModel):
    preset: str
    platform_name: str | None
    primary: str | None
    accent: str | None
    background: str | None
    text: str | None
    font: str | None
    sidebar_top: str | None
    sidebar_bottom: str | None
    logo_url: str | None = Field(description="relative to the API root; changes on upload")
    can_edit: bool = Field(description="the caller holds branding:write")
    updated_at: str | None

    @classmethod
    def of(cls, row, logo_url: str | None, can_edit: bool) -> BrandingOut:
        look = (
            Look() if row is None else Look(**{f.name: getattr(row, f.name) for f in fields(Look)})
        )
        return cls(
            **asdict(look),
            logo_url=logo_url,
            can_edit=can_edit,
            updated_at=utc_iso(row.updated_at) if row else None,
        )
