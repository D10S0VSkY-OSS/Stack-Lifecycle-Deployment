# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String, UniqueConstraint

from config.database import Base
from src.shared_kernel.infrastructure.tenant import workspace_column


class Aws_provider(Base):
    __tablename__ = "aws_provider"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    environment = Column(String(200), nullable=False)
    squad = Column(String(200), nullable=False)
    # Nullable: IRSA accounts (use_irsa=True) carry no static keys, only role_arn+region.
    access_key_id = Column(String(200), nullable=True)
    secret_access_key = Column(String(200), nullable=True)
    use_irsa = Column(Boolean, nullable=False, default=False)
    default_region = Column(String(200))
    profile_name = Column(String(200), nullable=True)
    role_arn = Column(String(200), nullable=True)
    source_profile = Column(String(200), nullable=True)
    extra_variables = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)
    __table_args__ = (UniqueConstraint("workspace_id", "squad", "environment"),)
