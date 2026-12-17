# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.infrastructure.tenant import (
    environment_column,
    project_column,
    workspace_column,
)


class ScanResult(Base):
    """A security scan: either an account scan against a live cloud account, or a
    static IaC scan against a stack's terraform source."""

    __tablename__ = "scan_results"
    workspace_id = workspace_column()
    project_id = project_column()
    environment_id = environment_column()
    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(20), nullable=False)  # aws | gcp | azure | iac
    account_id = Column(Integer, nullable=True)
    # The scan engine used: cloud (an account) | checkov | trivy (static IaC).
    scanner = Column(String(20), nullable=False, default="cloud")
    # For IaC scans: the stack name being scanned (null for cloud-account scans).
    target = Column(String(150), nullable=True)
    squad = Column(String(100), nullable=False)
    environment = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False, default="PENDING")  # PENDING/RUNNING/SUCCESS/FAILED
    fail_count = Column(Integer, default=0)
    pass_count = Column(Integer, default=0)
    # Structured findings JSON — MySQL MEDIUMTEXT to hold large scans (TEXT is
    # 64KB there); on Postgres/sqlite TEXT is already unbounded.
    summary = Column(
        MEDIUMTEXT().with_variant(Text, "postgresql").with_variant(Text, "sqlite"),
        nullable=True,
    )
    username = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, nullable=True)
