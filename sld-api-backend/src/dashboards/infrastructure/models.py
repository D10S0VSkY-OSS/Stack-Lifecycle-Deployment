# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Tables of dashboards and their charts (spec and layout stored as JSON)."""

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class DashboardRow(Base):
    __tablename__ = "dashboards"
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(String(32), primary_key=True)
    name = Column(String(80), nullable=False)
    squad = Column(String(100), nullable=False, index=True)
    kind = Column(String(20), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False)


class DashboardChartRow(Base):
    __tablename__ = "dashboard_charts"
    workspace_id = workspace_column()
    id = Column(String(32), primary_key=True)
    dashboard_id = Column(
        String(32), ForeignKey("dashboards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    spec = Column(JSON, nullable=False)
    layout = Column(JSON, nullable=False)
    created_by = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False)
