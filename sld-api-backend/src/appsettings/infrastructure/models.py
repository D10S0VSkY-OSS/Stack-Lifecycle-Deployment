# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import Boolean, Column, DateTime, String, Text

from config.database import Base


class AppSetting(Base):
    """A platform configuration value editable from the dashboard. The stored
    value takes precedence over the matching environment variable."""

    __tablename__ = "app_settings"
    key = Column(String(100), primary_key=True)
    value = Column(Text, nullable=True)
    category = Column(String(50), nullable=True)
    is_secret = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=datetime.datetime.now())
