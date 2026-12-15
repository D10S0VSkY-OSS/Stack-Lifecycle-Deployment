# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspaces and members (global, read before a workspace is known); projects, environments."""

import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.domain.cloud_view import UNIFIED
from src.tenancy.domain.project_term import DEFAULT_TERM
from src.tenancy.domain.workspace import ACTIVE
from src.users.infrastructure import models as _users  # noqa: F401  (users.id for the FK)


class WorkspaceRow(Base):
    __tablename__ = "workspaces"
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    slug = Column(String(40), nullable=False, unique=True)
    name = Column(String(80), nullable=False)
    status = Column(String(16), nullable=False, default=ACTIVE)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    # What the UI calls a project here (tenancy/domain/project_term.py); a label only.
    project_term = Column(String(16), nullable=False, server_default=DEFAULT_TERM)
    project_term_singular = Column(String(24), nullable=True)
    project_term_plural = Column(String(24), nullable=True)
    project_term_gender = Column(String(1), nullable=True)
    cloud_view = Column(String(16), nullable=False, server_default=UNIFIED)
    # The members' default UI language; NULL = each browser's own.
    locale = Column(String(5), nullable=True)


class WorkspacePinRow(Base):
    """A workspace with a fixed part on the platform (v1's `default`), held by id: a
    slug can be taken by anyone, a pin only by the bootstrap or v1 itself."""

    __tablename__ = "workspace_pins"
    name = Column(String(40), primary_key=True)
    workspace_id = Column(Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)


class WorkspaceMemberRow(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),)
    id = Column(Integer, primary_key=True)
    workspace_id = Column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_owner = Column(Boolean, nullable=False, default=False)
    joined_at = Column(DateTime, nullable=False, default=utc_now)
    # This member's own deployments view here; NULL = the workspace's default.
    cloud_view = Column(String(16), nullable=True)


class ProjectRow(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("workspace_id", "slug", name="uq_project_slug"),
        UniqueConstraint("workspace_id", "legacy_squad", name="uq_project_legacy_squad"),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(Uuid, ForeignKey("workspaces.id"), nullable=False, index=True)
    slug = Column(String(40), nullable=False)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    # The v1 squad this project stands for; v1 maps squad -> project through it.
    legacy_squad = Column(String(200), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class EnvironmentRow(Base):
    """project_id NULL: shared by every project of the workspace (the common case)."""

    __tablename__ = "environments"
    __table_args__ = (
        UniqueConstraint("workspace_id", "project_id", "slug", name="uq_environment_slug"),
        UniqueConstraint("workspace_id", "legacy_name", name="uq_environment_legacy_name"),
        # NULLs never collide in a unique constraint: the shared ones need their own.
        Index(
            "uq_environment_shared_slug",
            "workspace_id",
            "slug",
            unique=True,
            postgresql_where=text("project_id IS NULL"),
            sqlite_where=text("project_id IS NULL"),
        ),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(Uuid, ForeignKey("workspaces.id"), nullable=False, index=True)
    project_id = Column(Uuid, ForeignKey("projects.id"), nullable=True, index=True)
    slug = Column(String(40), nullable=False)
    name = Column(String(200), nullable=False)
    protected = Column(Boolean, nullable=False, default=False)
    # The v1 environment string this one stands for (shared environments only).
    legacy_name = Column(String(200), nullable=True)
    position = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utc_now)
