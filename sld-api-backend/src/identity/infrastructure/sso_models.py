# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""External identities linked to a user: one row per (provider, subject), and the
profile photo the last SSO sign-in brought (user_avatars)."""

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)

from config.database import Base
from src.shared_kernel.domain.clock import utc_now
from src.users.infrastructure import models as _users  # noqa: F401  (FK target)


class SsoIdentityRow(Base):
    __tablename__ = "sso_identities"
    __table_args__ = (UniqueConstraint("provider", "subject", name="uq_sso_identity"),)
    id = Column(Integer, primary_key=True)
    provider = Column(String(20), nullable=False)
    subject = Column(String(255), nullable=False)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    email = Column(String(100), nullable=False)
    linked_at = Column(DateTime, nullable=False, default=utc_now)


class UserAvatarRow(Base):
    """One per user, at most. Created by create_all (composition.models) like the above."""

    __tablename__ = "user_avatars"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    content_type = Column(String(20), nullable=False)
    data = Column(LargeBinary, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
