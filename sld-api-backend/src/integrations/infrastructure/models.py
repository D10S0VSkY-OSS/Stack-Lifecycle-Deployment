# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String, UniqueConstraint

from config.database import Base
from src.shared_kernel.infrastructure.tenant import workspace_column


class Integration(Base):
    __tablename__ = "integrations"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_integration_name"),)
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    provider = Column(String(30), nullable=False)
    base_url = Column(String(300), nullable=True)
    username = Column(String(200), nullable=True)
    # Encrypted (Fernet) — never stored in clear.
    token = Column(String(1000), nullable=False)
    # Squad scope; ["*"] means shared with everyone.
    squad = Column(JSON, nullable=False, default=list)
    # Encrypted per-value extra config.
    extra = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)
