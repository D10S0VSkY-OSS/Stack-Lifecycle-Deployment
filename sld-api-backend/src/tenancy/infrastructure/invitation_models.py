# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Invitations: read by token hash before the invitee is a member (no RLS, doc 2.2)."""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Uuid, text

from config.database import Base
from src.identity.infrastructure import models as _roles  # noqa: F401  (FK target)
from src.shared_kernel.domain.clock import utc_now
from src.tenancy.infrastructure import models as _places  # noqa: F401  (FK targets)


class InvitationRow(Base):
    __tablename__ = "invitations"
    __table_args__ = (
        # One pending invitation per address and workspace; accepted ones stay as history.
        Index(
            "uq_invitation_pending",
            "workspace_id",
            "email",
            unique=True,
            postgresql_where=text("accepted_at IS NULL"),
            sqlite_where=text("accepted_at IS NULL"),
        ),
    )
    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    workspace_id = Column(
        Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email = Column(String(200), nullable=False)
    role_id = Column(Uuid, ForeignKey("workspace_roles.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(Uuid, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    # One environment (of that project, or shared): accepting grants only it.
    environment_id = Column(Uuid, ForeignKey("environments.id", ondelete="CASCADE"), nullable=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)
    accepted_at = Column(DateTime, nullable=True)
    invited_by = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)
