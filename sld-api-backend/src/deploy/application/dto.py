# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/deployments (v2)."""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from src.deploy.domain.cloud import CLOUDS, ENGINES, Kind
from src.deploy.domain.entities.deploy import FileName, GitRef, Name, OptionalCron, RepoPath, Tag
from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso

# Where a deployment's events go: https to a host (no user:pass@), checked again on send.
WebhookUrl = Annotated[str, StringConstraints(pattern=r"^https://[A-Za-z0-9.-]+(:[0-9]+)?(/\S*)?$")]

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DeploymentQuery(PageQuery):
    project: str | None = Field(default=None, max_length=64, description="project id or slug")
    stack: str | None = Field(default=None, max_length=100, description="stack name")
    workflow_run: int | None = Field(default=None, ge=1, description="only this workflow run's")
    cloud: Literal[CLOUDS] | None = Field(default=None, description="derived provider")
    engine: Literal[ENGINES] | None = Field(default=None, description="the stack's IaC engine")


class DeploymentCreate(BaseModel):
    model_config = _STRICT
    name: Name
    stack: Name = Field(description="stack name")
    project: str = Field(max_length=64, description="project id or slug")
    environment: str = Field(max_length=64, description="environment id")
    branch: GitRef | None = Field(default=None, description="default: the stack's")
    variables: dict[str, Any] = Field(default_factory=dict)
    tfvar_file: FileName | None = None
    project_path: RepoPath | None = None
    tags: list[Tag] | None = None
    tf_version: str | None = Field(default=None, max_length=50)
    webhook_url: WebhookUrl | None = Field(default=None, max_length=500)
    start_time: OptionalCron = None
    destroy_time: OptionalCron = None
    source_deployment_id: int | None = Field(
        default=None, description="clone: its stored secrets back unchanged placeholders"
    )
    plan_only: bool = Field(default=False, description="first run is a plan; nothing applied")


class DeploymentOut(BaseModel):
    id: str
    name: str
    stack: str
    project_id: str | None
    environment_id: str | None
    project: str
    environment: str | None
    action: str | None
    task_id: str | None
    branch: str | None
    tags: list[str] | None
    tf_version: str | None
    project_path: str | None
    tfvar_file: str | None
    has_webhook: bool
    protected: bool
    requires_approval: bool
    approved: bool
    approved_by: str | None
    drift: bool | None
    drift_checked_at: str | None
    cost: dict | None
    policy_decision: dict | None = Field(description="last OPA decision: admission or plan gate")
    power_status: str | None = Field(
        default=None, description="on, off, partial or unknown; null = never powered"
    )
    cloud: str = Field(description="aws, gcp, azure, kubernetes or other; derived, a label")
    engine: str = Field(description="the stack's IaC engine (terraform when unset)")
    username: str
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row, kind: Kind) -> DeploymentOut:
        return cls(
            cloud=kind.cloud,
            engine=kind.engine,
            id=str(row.id),
            name=row.name,
            stack=row.stack_name,
            project_id=_text(row.project_id),
            environment_id=_text(row.environment_id),
            project=row.squad,
            environment=row.environment,
            action=row.action,
            task_id=row.task_id,
            branch=row.stack_branch,
            tags=row.tags,
            tf_version=row.tf_version,
            project_path=row.project_path,
            tfvar_file=row.tfvar_file,
            has_webhook=bool(row.webhook_url),  # a webhook URL can carry a token
            protected=bool(row.protected),
            requires_approval=bool(row.requires_approval),
            approved=bool(row.approved),
            approved_by=row.approved_by,
            drift=row.drift,
            drift_checked_at=_when(row.drift_checked_at),
            cost=row.cost if isinstance(row.cost, dict) else None,
            policy_decision=row.policy_decision if isinstance(row.policy_decision, dict) else None,
            power_status=row.power_status,
            username=row.username,
            created_at=_when(row.created_at),
            updated_at=_when(row.updated_at),
        )


class VariablesOut(BaseModel):
    variables: dict[str, Any] = Field(description="sensitive values masked")


class JobOut(BaseModel):
    """Queued work: follow it at /tasks/{task_id}."""

    deployment_id: str
    action: str
    task_id: str
    status: str = "queued"


class ApprovalCreate(BaseModel):
    model_config = _STRICT
    approve: bool = Field(default=True, description="false revokes the approval")


def _text(value) -> str | None:
    return None if value is None else str(value)


def _when(moment) -> str | None:
    return None if moment is None else utc_iso(moment)


class DeploymentUpdate(BaseModel):
    """What the next run uses; nothing runs until POST .../applies."""

    model_config = _STRICT
    branch: GitRef | None = None
    variables: dict[str, Any] | None = None
    tfvar_file: FileName | None = None
    project_path: RepoPath | None = None
    tags: list[Tag] | None = None
    tf_version: str | None = Field(default=None, max_length=50)
    webhook_url: WebhookUrl | None = Field(default=None, max_length=500)


class ProtectionIn(BaseModel):
    model_config = _STRICT
    protected: bool = Field(description="true: no change, destroy or delete until lifted")


class ApprovalRequirementIn(BaseModel):
    model_config = _STRICT
    requires_approval: bool = Field(description="true resets any earlier approval")


class ImportCreate(DeploymentCreate):
    """Adopt existing infrastructure: config and a plan are generated, nothing applied;
    the deployment then requires an approval before its first apply."""

    import_blocks: list[dict[str, str]] = Field(
        min_length=1,
        max_length=500,
        description="resources to adopt",
        examples=[[{"address": "aws_dynamodb_table.this", "id": "my-existing-table"}]],
    )
    plan_only: bool = Field(default=True, description="always: an import never applies")
