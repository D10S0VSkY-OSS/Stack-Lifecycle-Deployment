# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String

from config.database import Base
from src.shared_kernel.infrastructure.tenant import workspace_column


class ActivityLogs(Base):
    __tablename__ = "activity_logs"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), nullable=False)
    squad = Column(JSON, nullable=False)
    action = Column(String(200), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.now())
