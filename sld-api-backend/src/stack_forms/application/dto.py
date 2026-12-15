# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Wire shapes of the stack form (GET/PUT /stacks/{id}/form) and the preview."""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from src.stacks.domain.stacks import GitRef, GitUrl, RepoPath

Widget = Literal[
    "text", "select", "password", "textarea", "number", "toggle", "tags",
    "multiselect", "keyvalue", "json", "group", "rows",
]  # fmt: skip
VarName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_-]{0,127}$")]
Text = Annotated[str, StringConstraints(max_length=500)]
Scalar = str | int | float | bool


class VisibleWhenIo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: VarName
    equals: Scalar | None


class FieldIo(BaseModel):
    """The editable part of a field; derived keys are accepted and ignored."""

    model_config = ConfigDict(extra="ignore")
    widget: Widget | None = None
    label: Text = ""
    help: Annotated[str, StringConstraints(max_length=2000)] = ""
    options: list[Annotated[str, StringConstraints(max_length=200)]] = Field(
        default_factory=list, max_length=200
    )
    default: Any = None
    required: bool = False
    pattern: Annotated[str, StringConstraints(max_length=500)] | None = None
    visible_when: VisibleWhenIo | None = None
    env_defaults: dict[VarName, Any] = Field(default_factory=dict, max_length=50)

    @field_validator("pattern")
    @classmethod
    def _compiles(cls, pattern: str | None) -> str | None:
        try:
            re.compile(pattern or "")
        except re.error as error:
            raise ValueError(f"invalid pattern: {error}") from None
        return pattern or None


class SectionIo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    title: Annotated[str, StringConstraints(max_length=120)]
    fields: list[VarName] = Field(default_factory=list, max_length=500)


class FormIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    sections: list[SectionIo] = Field(max_length=50)
    fields: dict[VarName, FieldIo] = Field(max_length=500)

    def as_overlay(self) -> dict[str, Any]:
        # Only what the caller sent: an omitted key keeps the derived value.
        fields = {n: f.model_dump(exclude_unset=True) for n, f in self.fields.items()}
        return {"sections": [s.model_dump() for s in self.sections], "fields": fields}


class FormOut(BaseModel):
    """A full form: `fields[name]` also carries kind, sensitive, subfields and
    status (`ok`, `new` since the last save, `removed` from variables.tf)."""

    version: int
    customized: bool
    sections: list[dict[str, Any]]
    fields: dict[str, dict[str, Any]]


class PreviewIn(BaseModel):
    """Where to read variables.tf from, with the same limits as StackCreate."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    git_repo: GitUrl
    branch: GitRef = "main"
    project_path: RepoPath | None = ""
    iac_type: Literal[
        "terraform",
        "tofu",
        "terragrunt",
        "cloudformation",
        "pulumi",
        "cdk",
        "ansible",
        "helm",
        "kustomize",
    ] = "terraform"
    engine_options: dict[str, Any] = Field(default_factory=dict)
    squad_access: list[Annotated[str, StringConstraints(max_length=100)]] = ["*"]
