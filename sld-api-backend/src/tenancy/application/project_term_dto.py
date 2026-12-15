# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The project term as the API takes and gives it; a preset carries no words of its own."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from src.shared_kernel.domain.locale import Locale
from src.tenancy.domain.project_term import (
    CUSTOM_TERM,
    DEFAULT_TERM,
    TERM_KEYS,
    ProjectTerm,
    is_label,
    term_of,
)


def _known(key: str) -> str:
    if key not in TERM_KEYS:
        raise ValueError(f"must be one of {', '.join(sorted(TERM_KEYS))}")
    return key


def _label(value: str) -> str:
    if not is_label(value):
        raise ValueError("1-24 letters, single spaces between words")
    return value


Label = Annotated[str, AfterValidator(_label)]


class ProjectTermIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: Annotated[str, AfterValidator(_known)] = DEFAULT_TERM
    singular: Label | None = None
    plural: Label | None = None
    gender: Literal["m", "f"] | None = None

    @model_validator(mode="after")
    def _words_only_when_custom(self) -> ProjectTermIn:
        words = (self.singular, self.plural, self.gender)
        if self.key == CUSTOM_TERM and None in words:
            raise ValueError("a custom term needs singular, plural and gender")
        if self.key != CUSTOM_TERM and words != (None, None, None):
            raise ValueError("a preset term takes no singular, plural or gender")
        return self

    def term(self) -> ProjectTerm:
        return term_of(self.key, self.singular, self.plural, self.gender)


class ProjectTermOut(BaseModel):
    key: str
    singular: str
    plural: str
    gender: Literal["m", "f"]

    @classmethod
    def of(cls, row) -> ProjectTermOut:
        found = term_of(
            row.project_term,
            row.project_term_singular,
            row.project_term_plural,
            row.project_term_gender,
        )
        return cls(key=found.key, singular=found.singular, plural=found.plural, gender=found.gender)


CloudView = Literal["unified", "per_provider"]


class WorkspaceSettingsIn(BaseModel):
    """Workspace-wide settings; each one left out stays as it is."""

    model_config = ConfigDict(extra="forbid")
    project_term: ProjectTermIn | None = None
    cloud_view: CloudView | None = Field(default=None, description="members' default view")
    locale: Locale | None = Field(
        default=None, description="members' default UI language; null = each browser's own"
    )


class MyPreferencesIn(BaseModel):
    """The caller's own view in this workspace; null goes back to the workspace's."""

    model_config = ConfigDict(extra="forbid")
    cloud_view: CloudView | None
