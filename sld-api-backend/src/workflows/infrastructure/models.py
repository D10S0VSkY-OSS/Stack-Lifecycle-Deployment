# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class Workflow(Base):
    __tablename__ = "workflows"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_workflow_name"),)
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    squad = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    # env0-style spec: {"environments": {key: {...}}}
    definition = Column(JSON, nullable=False)
    username = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="PENDING")
    squad = Column(String(100), nullable=False)
    username = Column(String(50), nullable=True)
    # What every node in this run executes: plan / apply / destroy.
    action = Column(String(20), nullable=False, default="apply")
    # Variables for ${...} interpolation at run time.
    variables = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)


class WorkflowRunNode(Base):
    __tablename__ = "workflow_run_nodes"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    key = Column(String(100), nullable=False)
    name = Column(String(200), nullable=True)
    status = Column(String(20), nullable=False, default="PENDING")
    needs = Column(JSON, nullable=True)
    # Resolved node spec (stack_name/environment/squad/variables) for triggering.
    spec = Column(JSON, nullable=True)
    requires_approval = Column(Boolean, default=False)
    approved = Column(Boolean, default=False)
    disabled = Column(Boolean, default=False)
    deploy_id = Column(Integer, nullable=True)
    task_id = Column(String(36), nullable=True)
    error = Column(Text, nullable=True)
    # Terraform outputs captured when the node's deploy succeeds, so dependent
    # nodes can reference them via ${<node_key>.outputs.<name>} in their variables.
    outputs = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)
