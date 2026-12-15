# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Platform settings: a secret is shown as `***`; sending `***` back keeps it."""

from pydantic import BaseModel, ConfigDict, Field


class PlatformSettingOut(BaseModel):
    key: str
    category: str
    label: str
    secret: bool
    has_value: bool
    value: str = Field(description="`***` for a stored secret")


class PlatformSettingsOut(BaseModel):
    items: list[PlatformSettingOut]


class PlatformSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    values: dict[str, str] = Field(max_length=200, description="key -> value; `***` keeps a secret")


class PlatformSettingsUpdated(BaseModel):
    updated: list[str]
