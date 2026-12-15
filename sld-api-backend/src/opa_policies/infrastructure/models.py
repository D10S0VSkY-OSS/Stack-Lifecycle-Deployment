# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)

from config.database import Base
from src.shared_kernel.domain.clock import utc_now


class OpaPolicyRow(Base):
    """A workspace's Rego policy; `version` grows on every change of its text or state."""

    __tablename__ = "opa_policies"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_opa_policy_name"),)
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = Column(String(80), nullable=False)
    description = Column(String(400), nullable=False, default="")
    rego = Column(Text, nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    version = Column(Integer, nullable=False, default=1)
    updated_by = Column(String(100), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now)
