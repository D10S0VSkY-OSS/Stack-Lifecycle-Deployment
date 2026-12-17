# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/schedules (v2)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.scheduler.domain.actions import SCAN_KINDS
from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)

ScheduleAction = Literal[
    "apply", "destroy", "plan", "drift", "power_off", "power_on", "custodian", "security_scan"
]
DEPLOY_ACTIONS = frozenset({"apply", "destroy", "plan", "drift", "power_off", "power_on"})
# action -> the target field it needs
TARGET_OF = {**dict.fromkeys(DEPLOY_ACTIONS, "deployment_id"), "custodian": "policy_id"}
TARGET_OF["security_scan"] = "account_id"
# a stored schedule's target_kind -> the same field
FIELD_OF_KIND = {
    "deploy": "deployment_id",
    "policy": "policy_id",
    **{kind: kind for kind in SCAN_KINDS.values()},
}


class ScheduleQuery(PageQuery):
    deployment_id: int | None = Field(default=None, description="only this deployment's")


class ScheduleCreate(BaseModel):
    model_config = _STRICT
    action: ScheduleAction
    cron: str = Field(min_length=9, max_length=100, examples=["0 6 * * 1-5"])
    timezone: str = Field(default="UTC", max_length=64, examples=["Europe/Madrid"])
    enabled: bool = True
    deployment_id: int | None = Field(default=None, description="for deployment actions")
    policy_id: int | None = Field(default=None, description="for custodian")
    account_id: int | None = Field(
        default=None, description="cloud account or cluster binding, for security_scan"
    )
    provider: Literal["aws", "gcp", "azure", "kubernetes"] = Field(
        default="aws", description="the account's provider, for security_scan"
    )

    @model_validator(mode="after")
    def _one_target(self) -> ScheduleCreate:
        if getattr(self, TARGET_OF[self.action]) is None:
            raise ValueError(f"{self.action} needs {TARGET_OF[self.action]}")
        return self

    def target_field(self) -> str:
        """Which finder looks the target up; an account's says its provider."""
        return (
            SCAN_KINDS[self.provider] if self.action == "security_scan" else TARGET_OF[self.action]
        )

    def target_id(self) -> int:
        return getattr(self, TARGET_OF[self.action])


class ScheduleUpdate(BaseModel):
    model_config = _STRICT
    cron: str | None = Field(default=None, min_length=9, max_length=100)
    timezone: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None


class ScheduleOut(BaseModel):
    id: str
    action: str
    target_kind: str
    target_id: str | None
    project_id: str | None
    cron: str
    timezone: str
    enabled: bool
    source: str
    owner_id: str | None
    next_run_at: str | None
    last_run_at: str | None
    last_status: str | None
    created_at: str | None

    @classmethod
    def of(cls, row) -> ScheduleOut:
        return cls(
            id=str(row.id),
            action=row.action,
            target_kind=row.target_kind,
            target_id=_text(row.target_id if row.target_id is not None else row.deploy_id),
            project_id=_text(row.project_id),
            cron=row.cron,
            timezone=row.timezone or "UTC",
            enabled=bool(row.enabled),
            source=row.source,
            owner_id=_text(row.created_by),
            next_run_at=_when(row.next_run_at),
            last_run_at=_when(row.last_run_at),
            last_status=row.last_status,
            created_at=_when(row.created_at),
        )


class ScheduleRunOut(BaseModel):
    id: str
    schedule_id: str
    trigger: str
    status: str
    task_id: str | None
    due_at: str | None
    detail: str | None
    created_at: str | None
    resolved_at: str | None

    @classmethod
    def of(cls, row) -> ScheduleRunOut:
        return cls(
            id=str(row.id),
            schedule_id=str(row.schedule_id),
            trigger=row.trigger,
            status=row.status,
            task_id=row.task_id,
            due_at=_when(row.due_at),
            detail=row.detail,
            created_at=_when(row.created_at),
            resolved_at=_when(row.resolved_at),
        )


def _text(value) -> str | None:
    return None if value is None else str(value)


def _when(moment) -> str | None:
    return None if moment is None else utc_iso(moment)
