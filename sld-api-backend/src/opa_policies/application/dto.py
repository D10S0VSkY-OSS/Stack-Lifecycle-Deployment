# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel, ConfigDict, Field

REGO_LIMIT = 64 * 1024


class OpaPolicyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = Field(default="", max_length=400)
    rego: str = Field(min_length=1, max_length=REGO_LIMIT)
    enabled: bool = True


class OpaPolicyOut(BaseModel):
    id: str
    name: str
    description: str
    rego: str
    enabled: bool
    version: int
    updated_by: str
    updated_at: str


class OpaEvaluationIn(BaseModel):
    """A draft policy against a sample input; nothing is saved."""

    model_config = ConfigDict(extra="forbid")
    rego: str = Field(min_length=1, max_length=REGO_LIMIT)
    input: dict


class VerdictOut(BaseModel):
    allowed: bool
    denies: list[str]
    require_plan_json: bool


class OpaExampleOut(BaseModel):
    key: str
    description: str
    rego: str
