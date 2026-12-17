# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.dialects.mysql import MEDIUMTEXT

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class Policy(Base):
    """A governance/cost policy instance: a chosen built-in template + its
    parameters, bound to a cloud account, in either detect (read-only) or
    enforce (acts on resources) mode. The actual policy-engine YAML is never
    stored — it's compiled from the template + params at run time.
    """

    __tablename__ = "policies"
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    template_key = Column(String(80), nullable=False)
    params = Column(
        MEDIUMTEXT().with_variant(Text, "postgresql").with_variant(Text, "sqlite"), nullable=True
    )  # JSON-encoded params
    # detect = report only (engine dryrun, actions stripped); enforce = act.
    mode = Column(String(10), nullable=False, default="detect")
    provider = Column(String(20), nullable=False, default="aws")
    account_id = Column(Integer, nullable=True)
    region = Column(String(40), nullable=True)
    squad = Column(String(100), nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_by = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, nullable=True)


class PolicyRun(Base):
    """One execution of a Policy. Mirrors scan_results: a status + a JSON summary
    of what the run matched (and, in enforce mode, acted on)."""

    __tablename__ = "policy_runs"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    policy_id = Column(Integer, nullable=False, index=True)
    status = Column(String(20), nullable=False, default="PENDING")  # PENDING/RUNNING/SUCCESS/FAILED
    mode = Column(String(10), nullable=False, default="detect")
    matched_count = Column(Integer, default=0)
    acted_count = Column(Integer, default=0)
    summary = Column(
        MEDIUMTEXT().with_variant(Text, "postgresql").with_variant(Text, "sqlite"),
        nullable=True,
    )
    username = Column(String(50), nullable=True)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, nullable=True)
