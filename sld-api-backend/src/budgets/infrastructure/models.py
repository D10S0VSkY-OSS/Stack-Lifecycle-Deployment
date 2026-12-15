# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, UniqueConstraint

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class Budget(Base):
    """A monthly cloud-spend budget assigned to a squad (set by a master/owner).

    Deployment cost estimates are compared against the owning squad's budget to
    show usage and warn when a squad is over (or near) its limit."""

    __tablename__ = "budgets"
    # One per squad in a workspace (p8_03); another workspace's squad never collides.
    __table_args__ = (UniqueConstraint("workspace_id", "squad", name="uq_budget_squad"),)
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(Integer, primary_key=True, index=True)
    squad = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)  # monthly limit
    currency = Column(String(8), nullable=False, default="USD")
    notes = Column(String(300), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)
