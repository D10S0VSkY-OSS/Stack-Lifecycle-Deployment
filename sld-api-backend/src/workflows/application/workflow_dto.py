# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/workflows and /workflow-runs (v2)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso
from src.workflows.application.dto import WorkflowDefinition

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
_SPEC_VIEW = ("kind", "when", "stage", "position", "approvers", "stack_name", "environment")


def _when(moment) -> str | None:
    return utc_iso(moment) if moment else None


class WorkflowIn(BaseModel):
    model_config = _STRICT
    name: str = Field(min_length=1, max_length=100)
    project: str = Field(max_length=64, description="project id or slug")
    description: str = Field(default="", max_length=2000)
    definition: WorkflowDefinition


class WorkflowOut(BaseModel):
    id: str
    name: str
    project_id: str | None
    project: str
    description: str | None
    definition: dict
    username: str | None
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row) -> WorkflowOut:
        return cls(
            id=str(row.id),
            name=row.name,
            project_id=str(row.project_id) if row.project_id else None,
            project=row.squad,
            description=row.description,
            definition=row.definition or {},
            username=row.username,
            created_at=_when(row.created_at),
            updated_at=_when(row.updated_at),
        )


class RunCreate(BaseModel):
    model_config = _STRICT
    action: Literal["plan", "apply", "destroy"] = "apply"
    variables: dict[str, Any] = Field(default_factory=dict, description="for ${...} in nodes")


class NodeOut(BaseModel):
    key: str
    name: str | None
    status: str
    needs: list[str]
    requires_approval: bool
    approved: bool
    disabled: bool
    deploy_id: str | None
    task_id: str | None
    error: str | None
    outputs: dict | None
    spec: dict = Field(description="kind, when, stage, position, approvers, stack, environment")

    @classmethod
    def of(cls, node) -> NodeOut:
        spec = node.spec or {}
        return cls(
            key=node.key,
            name=node.name,
            status=node.status,
            needs=node.needs or [],
            requires_approval=bool(node.requires_approval),
            approved=bool(node.approved),
            disabled=bool(node.disabled),
            deploy_id=str(node.deploy_id) if node.deploy_id else None,
            task_id=node.task_id,
            error=node.error,
            outputs=node.outputs or None,
            spec={field: spec.get(field) for field in _SPEC_VIEW},
        )


class RunOut(BaseModel):
    id: str
    workflow_id: str
    status: str
    project: str
    action: str
    username: str | None
    created_at: str | None
    nodes: list[NodeOut]

    @classmethod
    def of(cls, run, nodes) -> RunOut:
        return cls(
            id=str(run.id),
            workflow_id=str(run.workflow_id),
            status=run.status,
            project=run.squad,
            action=run.action or "apply",
            username=run.username,
            created_at=_when(run.created_at),
            nodes=[NodeOut.of(n) for n in nodes],
        )
