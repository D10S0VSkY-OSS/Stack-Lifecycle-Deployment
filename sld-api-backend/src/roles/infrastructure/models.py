# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String

from config.database import Base


class Role(Base):
    """A role = a key + a human label + a set of capabilities. Built-in roles are
    owner, admin, developer, service, viewer, auditor and finops; admins can add
    custom roles by picking capabilities (an OPA-style permission abstraction)."""

    __tablename__ = "roles"
    id = Column(Integer, primary_key=True, index=True)
    # Stored value placed in users.role (e.g. "owner", or a custom "platform_ro").
    key = Column(String(50), nullable=False, unique=True)
    label = Column(String(80), nullable=False)
    description = Column(String(300), nullable=True)
    capabilities = Column(JSON, nullable=False, default=list)
    builtin = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime, nullable=True)
