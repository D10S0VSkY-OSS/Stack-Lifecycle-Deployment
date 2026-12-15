# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Roles of a workspace and who holds them where: the rows Casbin policies are built from."""

import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure import models as _tenancy  # noqa: F401  (FK targets)


class WorkspaceRoleRow(Base):
    __tablename__ = "workspace_roles"
    __table_args__ = (UniqueConstraint("workspace_id", "key", name="uq_workspace_role_key"),)
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key = Column(String(60), nullable=False)  # v1 mirrors: "v1-" + a 50-character key
    name = Column(String(80), nullable=False)
    description = Column(String(300), nullable=True)
    permissions = Column(JSON, nullable=False, default=list)
    is_system = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class RoleBindingRow(Base):
    """No project: every project; no environment: every environment."""

    __tablename__ = "role_bindings"
    __table_args__ = (
        UniqueConstraint(
            "member_id",
            "role_id",
            "project_id",
            "environment_id",
            name="uq_role_binding",
            postgresql_nulls_not_distinct=True,
        ),
    )
    id = Column(Integer, primary_key=True)
    member_id = Column(
        Integer, ForeignKey("workspace_members.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id = Column(
        Uuid, ForeignKey("workspace_roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id = Column(Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    environment_id = Column(Uuid, ForeignKey("environments.id", ondelete="CASCADE"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
