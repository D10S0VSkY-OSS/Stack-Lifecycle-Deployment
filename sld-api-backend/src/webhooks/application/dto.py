# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /webhooks and /webhook-triggers. A secret goes out once,
when it is made; of a destination only its target is shown, never its settings."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.shared_kernel.domain.clock import utc_iso
from src.webhooks.application.destinations import DestinationIn
from src.webhooks.domain.template import parsed
from src.webhooks.domain.topics import Topic

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
Name = Field(min_length=1, max_length=100)
VariableName = Field(default_factory=list, max_length=20, description="names a call may set")


class WebhookCreate(BaseModel):
    model_config = _STRICT
    name: str = Name
    topics: list[Topic] = Field(min_length=1, max_length=5)
    destination: DestinationIn
    template: str | None = Field(
        default=None, max_length=20_000, description="JSON object with {{deployment.name}} gaps"
    )

    @field_validator("template")
    @classmethod
    def _json(cls, text: str | None) -> str | None:
        if text:
            parsed(text)
        return text or None


class Switch(BaseModel):
    model_config = _STRICT
    enabled: bool


class WebhookOut(BaseModel):
    id: str
    name: str
    kind: str
    target: str = Field(description="where it goes, without credentials")
    topics: list[str]
    enabled: bool
    created_at: str

    @classmethod
    def of(cls, row, target: str) -> WebhookOut:
        return cls(
            id=str(row.id),
            name=row.name,
            kind=row.kind,
            target=target,
            topics=row.topics,
            enabled=row.enabled,
            created_at=utc_iso(row.created_at),
        )


class WebhookCreated(WebhookOut):
    secret: str | None = Field(description="signs each delivery; shown once, webhooks only")


class DeliveryOut(BaseModel):
    id: str
    event: str
    status: str
    attempts: int
    response_status: int | None
    error: str | None
    next_attempt_at: str | None
    created_at: str

    @classmethod
    def of(cls, row) -> DeliveryOut:
        return cls(
            id=str(row.id),
            event=row.payload["event"],
            status=row.status,
            attempts=row.attempts,
            response_status=row.response_status,
            error=row.error,
            next_attempt_at=utc_iso(row.next_attempt_at) if row.next_attempt_at else None,
            created_at=utc_iso(row.created_at),
        )


class TriggerCreate(BaseModel):
    model_config = _STRICT
    name: str = Name
    target_kind: Literal["deployment", "workflow"]
    target_id: int = Field(ge=1, le=2**31 - 1)
    action: Literal["plan", "apply", "destroy", "drift", "power_off", "power_on"]
    branch: str | None = Field(default=None, max_length=200, description="only pushes to it")
    variables: list[str] = VariableName

    @model_validator(mode="after")
    def _fits(self) -> TriggerCreate:
        if self.target_kind == "workflow" and self.action not in ("plan", "apply", "destroy"):
            raise ValueError("a workflow can be planned, applied or destroyed")
        if self.target_kind == "deployment" and self.variables:
            raise ValueError("only a workflow takes variables from a call")
        return self


class TriggerOut(BaseModel):
    id: str
    name: str
    path: str = Field(description="where to send the POST, after the platform's address")
    target_kind: str
    target_id: str
    action: str
    branch: str | None
    variables: list[str]
    enabled: bool
    owner_id: str | None
    created_at: str

    @classmethod
    def of(cls, row) -> TriggerOut:
        return cls(
            id=str(row.id),
            name=row.name,
            path=f"/api/v2/hooks/{row.workspace_id}/{row.id}",
            target_kind=row.target_kind,
            target_id=str(row.target_id),
            action=row.action,
            branch=row.branch,
            variables=row.variables or [],
            enabled=row.enabled,
            owner_id=str(row.created_by) if row.created_by else None,
            created_at=utc_iso(row.created_at),
        )


class TriggerCreated(TriggerOut):
    secret: str = Field(description="proves who calls; shown once")


class CallOut(BaseModel):
    id: str
    status: str
    detail: str | None
    ref: str | None = Field(description="the task or workflow run it started")
    created_at: str

    @classmethod
    def of(cls, row) -> CallOut:
        return cls(
            id=str(row.id),
            status=row.status,
            detail=row.detail,
            ref=row.ref,
            created_at=utc_iso(row.created_at),
        )


class HookAnswer(BaseModel):
    """What an outside caller learns: never why the platform refused in detail."""

    id: str
    status: Literal["accepted", "ignored", "duplicate"]
