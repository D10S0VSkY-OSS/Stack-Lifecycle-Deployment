# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workflow definition DTOs.

`environments` stays the node map so legacy definitions (stack_name /
environment / needs / requiresApproval) keep working; every newer field is
optional and defaults to the legacy behaviour."""

from typing import Any, Literal

from pydantic import BaseModel, Field, constr

NodeKind = Literal[
    "stack", "rollback", "approval", "condition", "join", "trigger", "delay", "notify"
]
NodeWhen = Literal["success", "failure", "always", "true", "false"]
ConditionOp = Literal["eq", "ne", "gt", "lt", "contains", "exists", "truthy"]

MAX_DELAY_SECONDS = 7 * 24 * 3600


class NodeCondition(BaseModel):
    """`<node>.outputs.<output> <op> <value>` — evaluated by a condition node."""

    node: str
    output: str
    op: ConditionOp = "eq"
    value: Any = None


class NodePosition(BaseModel):
    x: float
    y: float


class WorkflowNode(BaseModel):
    """One node of the DAG. `kind` stack (default) deploys a stack."""

    kind: NodeKind = "stack"
    name: str | None = None
    stack_name: constr(strip_whitespace=True) | None = None
    environment: constr(strip_whitespace=True) | None = None
    # Squad defaults to the run's squad when omitted.
    squad: str | None = None
    variables: dict[str, Any] = {}
    needs: list[str] = []
    when: NodeWhen = "success"
    # Sugar: run these nodes when this one fails (folded into their needs/when).
    on_failure: list[str] = []
    requiresApproval: bool = False
    # Usernames allowed to approve; empty = any member of the workflow's squad.
    approvers: list[str] = []
    # May be a literal bool or a "${VAR}" placeholder resolved from run variables.
    disabled: Any = False
    condition: NodeCondition | None = None
    # rollback: the stack node whose deployment is destroyed.
    target: str | None = None
    delay_seconds: int | None = Field(default=None, ge=1, le=MAX_DELAY_SECONDS)
    message: str | None = Field(default=None, max_length=500)
    # Kanban column (defaults to the environment in the UI) and canvas position.
    stage: str | None = Field(default=None, max_length=50)
    position: NodePosition | None = None


class WorkflowDefinition(BaseModel):
    environments: dict[str, WorkflowNode]


class WorkflowCreate(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=100)
    squad: constr(strip_whitespace=True)
    description: str | None = ""
    definition: WorkflowDefinition

    def stored_definition(self) -> dict:
        """The definition as persisted: unset optional fields are left out."""
        return self.definition.model_dump(exclude_none=True, exclude_defaults=True)
