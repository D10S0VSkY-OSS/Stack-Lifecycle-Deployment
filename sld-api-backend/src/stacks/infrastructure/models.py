# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from config.database import Base
from src.shared_kernel.infrastructure.tenant import tenancy_only, workspace_column


class Stack(Base):
    __tablename__ = "stacks"
    __table_args__ = (UniqueConstraint("workspace_id", "stack_name", name="uq_stack_name"),)
    workspace_id = workspace_column()
    # Project ids allowed to use the stack; [] = every project (squad "*").
    project_ids = tenancy_only(Column(JSON))
    id = Column(Integer, primary_key=True, index=True)
    stack_name = Column(String(50))
    git_repo = Column(String(200))
    branch = Column(String(50))
    task_id = Column(String(200))
    var_json = Column(JSON)
    var_list = Column(JSON)
    tags = Column(JSON)
    squad_access = Column(JSON)
    iac_type = Column(String(30))
    tf_version = Column(String(30))
    engine_options = Column(JSON)
    project_path = Column(String(50))
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime)
    description = Column(Text())
    user_id = Column(Integer)
    username = Column(String(50))
    icon_path = Column(String(255))
    icon = Column(String(40))  # a key of src/stacks/domain/icons.py (bootstrap p8_05)
    # Gate a nivel de stack: sus deployments nacen requiriendo aprobación de un
    # Infrastructure-admin antes de cualquier apply (el plan queda libre).
    requires_admin_approval = Column(Boolean, nullable=True, default=False)
    deploy = relationship("Deploy")


class StackMonorepo(Base):
    """Where a workspace saves the stacks it composes: at most one row each."""

    __tablename__ = "stack_monorepos"
    __table_args__ = (UniqueConstraint("workspace_id", name="uq_stack_monorepo"),)
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True)
    git_repo = Column(String(200), nullable=False)
