# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Uuid

from config.database import Base
from src.shared_kernel.infrastructure.tenant import tenancy_only, workspace_column


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(100), nullable=False)
    fullname = Column(String(100), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    role = Column(JSON, nullable=False)
    squad = Column(JSON, nullable=False)
    is_active = Column(Boolean(), default=True)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime)
    # The UI language this user picked; NULL = the workspace's default, else the browser's.
    locale = Column(String(5), nullable=True)
    # stacks = relationship("Stack", back_populates="owner")


class ApiKey(Base):
    """A personal API key a user can mint to authenticate against the API
    (Authorization: Bearer sld_...). Only the SHA-256 hash is stored."""

    __tablename__ = "api_keys"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    prefix = Column(String(16), nullable=False)  # shown so a key is recognisable
    key_hash = Column(String(64), nullable=False, unique=True, index=True)
    revoked = Column(Boolean(), default=False)
    created_at = Column(DateTime, default=datetime.datetime.now())
    last_used_at = Column(DateTime, nullable=True)
    # A v2 key acts as its user, capped to this role; None (legacy keys): the user alone.
    # Deleting the role deletes its keys: a key never falls back to wider rights.
    role_id = tenancy_only(
        Column(Uuid, ForeignKey("workspace_roles.id", ondelete="CASCADE"), nullable=True)
    )
