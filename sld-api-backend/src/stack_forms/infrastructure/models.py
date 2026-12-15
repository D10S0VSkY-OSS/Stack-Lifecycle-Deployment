# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The stored overlay of a stack's deploy form (one row per stack)."""

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String

from config.database import Base
from src.shared_kernel.infrastructure.tenant import workspace_column


class StackFormRow(Base):
    __tablename__ = "stack_forms"
    workspace_id = workspace_column()
    stack_id = Column(Integer, ForeignKey("stacks.id", ondelete="CASCADE"), primary_key=True)
    overlay = Column(JSON, nullable=False)
    updated_by = Column(String(50), nullable=False)
    updated_at = Column(DateTime, nullable=False)
