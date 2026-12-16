# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""workspace_branding: one row per workspace, none = the default preset as is."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, LargeBinary, String, Uuid
from sqlalchemy.orm import deferred

from config.database import Base
from src.branding.domain.look import DEFAULT_PRESET
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure import models as _tenancy  # noqa: F401  (workspaces.id)


class WorkspaceBrandingRow(Base):
    __tablename__ = "workspace_branding"
    workspace_id = Column(Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True)
    platform_name = Column(String(40), nullable=True)
    preset = Column(String(20), nullable=False, default=DEFAULT_PRESET)
    primary = Column(String(7), nullable=True)
    accent = Column(String(7), nullable=True)
    background = Column(String(7), nullable=True)
    text = Column(String(7), nullable=True)
    font = Column(String(20), nullable=True)
    sidebar_top = Column(String(7), nullable=True)
    sidebar_bottom = Column(String(7), nullable=True)
    # Deferred: reading the branding never loads the image.
    logo = deferred(Column(LargeBinary, nullable=True))
    logo_type = Column(String(20), nullable=True)
    logo_sha = Column(String(8), nullable=True)
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=utc_now)
