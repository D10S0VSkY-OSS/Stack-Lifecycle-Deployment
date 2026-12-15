# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""cloud_accounts and cloud_account_bindings."""

import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure import models as _tenancy  # noqa: F401  (FK targets)

# Every project, or one project: never both.
SCOPE_CHECK = "NOT (all_projects AND project_id IS NOT NULL)"
SCOPE_CHECK_NAME = "ck_cloud_account_binding_scope"
# Stands for "any" in the unique index: NULLs never collide in a plain one.
_ANY = text("'00000000-0000-0000-0000-000000000000'")


# v1 ids of providers that never had a v1 table (ssh); create_all makes it.
SSH_LEGACY_IDS = Sequence("cloud_account_ssh_legacy_id_seq", metadata=Base.metadata)
KUBE_LEGACY_IDS = Sequence("cloud_account_kubernetes_legacy_id_seq", metadata=Base.metadata)
VSPHERE_LEGACY_IDS = Sequence("cloud_account_vsphere_legacy_id_seq", metadata=Base.metadata)


class CloudAccountRow(Base):
    __tablename__ = "cloud_accounts"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_cloud_account_name"),)
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(Uuid, ForeignKey("workspaces.id"), nullable=False, index=True)
    provider = Column(String(16), nullable=False)
    name = Column(String(120), nullable=False)
    mode = Column(String(16), nullable=False)
    region = Column(String(64), nullable=True)
    settings = Column(JSON, nullable=False, default=dict)  # public refs
    # Fernet token (SLD_SECRET_VAULT) of {"credentials": {...}, "variables": {...}}.
    sealed_secret = Column(Text, nullable=True)
    status = Column(String(16), nullable=False)
    reason = Column(String(200), nullable=True)
    checked_at = Column(DateTime, nullable=True)
    check_task_id = Column(String(64), nullable=True)
    created_by = Column(Integer, nullable=True)
    # Naive, like the v1 tables they replace: v1 answers show them unchanged.
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=True)


class CloudAccountBindingRow(Base):
    __tablename__ = "cloud_account_bindings"
    __table_args__ = (
        UniqueConstraint("provider", "legacy_id", name="uq_cloud_account_binding_legacy_id"),
        CheckConstraint(SCOPE_CHECK, name=SCOPE_CHECK_NAME),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(Uuid, ForeignKey("workspaces.id"), nullable=False, index=True)
    account_id = Column(
        Uuid, ForeignKey("cloud_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider = Column(String(16), nullable=False)  # the account's, for the unique index
    project_id = Column(Uuid, ForeignKey("projects.id"), nullable=True, index=True)
    environment_id = Column(Uuid, ForeignKey("environments.id"), nullable=True, index=True)
    # Opt-in made in v2: serves every project. Without it, no project = v1 squad "*".
    all_projects = Column(Boolean, nullable=False, default=False)
    # The v1 id of this (account, squad, environment) row; v1 routes and scans use it.
    legacy_id = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


Index(
    "uq_cloud_account_binding_scope",
    CloudAccountBindingRow.workspace_id,
    CloudAccountBindingRow.provider,
    CloudAccountBindingRow.all_projects,
    func.coalesce(CloudAccountBindingRow.project_id, _ANY),
    func.coalesce(CloudAccountBindingRow.environment_id, _ANY),
    unique=True,
)
