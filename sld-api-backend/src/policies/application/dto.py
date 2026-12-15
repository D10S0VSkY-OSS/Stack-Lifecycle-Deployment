# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/governance (v2): governance policies."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.policies.domain.params import decode_params
from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
Mode = Literal["detect", "enforce"]


def _when(moment) -> str | None:
    return utc_iso(moment) if moment else None


class TemplateQuery(BaseModel):
    section: Literal["security", "finops"] | None = Field(
        default=None, description="only templates of this section"
    )


class GovernancePolicyCreate(BaseModel):
    model_config = _STRICT
    name: str = Field(min_length=1, max_length=150)
    template_key: str = Field(min_length=1, max_length=80)
    project: str = Field(max_length=64, description="project id or slug")
    params: dict[str, Any] = Field(default_factory=dict)
    mode: Mode = "detect"
    provider: Literal["aws", "gcp", "azure"] = "aws"
    account_id: int | None = Field(default=None, description="cloud account it runs against")
    region: str | None = Field(default=None, max_length=40)
    enabled: bool = True


class GovernancePolicyUpdate(BaseModel):
    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=150)
    params: dict[str, Any] | None = None
    mode: Mode | None = None
    region: str | None = Field(default=None, max_length=40)
    enabled: bool | None = None


class PolicyRunOut(BaseModel):
    id: str
    policy_id: str
    status: str
    mode: str
    matched_count: int
    acted_count: int
    summary: dict | None
    username: str | None
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row) -> PolicyRunOut:
        summary = decode_params(row.summary) if row.summary else None
        return cls(
            id=str(row.id),
            policy_id=str(row.policy_id),
            status=row.status,
            mode=row.mode,
            matched_count=row.matched_count or 0,
            acted_count=row.acted_count or 0,
            summary=summary or None,
            username=row.username,
            created_at=_when(row.created_at),
            updated_at=_when(row.updated_at),
        )


class GovernancePolicyOut(BaseModel):
    id: str
    name: str
    template_key: str
    params: dict
    mode: str
    provider: str
    account_id: int | None
    region: str | None
    project_id: str | None
    project: str
    enabled: bool
    created_by: str | None
    created_at: str | None
    updated_at: str | None
    last_run: PolicyRunOut | None = None

    @classmethod
    def of(cls, row, last_run=None) -> GovernancePolicyOut:
        return cls(
            id=str(row.id),
            name=row.name,
            template_key=row.template_key,
            params=decode_params(row.params),
            mode=row.mode,
            provider=row.provider,
            account_id=row.account_id,
            region=row.region,
            project_id=str(row.project_id) if row.project_id else None,
            project=row.squad,
            enabled=bool(row.enabled),
            created_by=row.created_by,
            created_at=_when(row.created_at),
            updated_at=_when(row.updated_at),
            last_run=PolicyRunOut.of(last_run) if last_run else None,
        )


class PolicyRunQueued(BaseModel):
    run_id: str
    status: str = "PENDING"
    mode: str


class RunQuery(PageQuery):
    pass
