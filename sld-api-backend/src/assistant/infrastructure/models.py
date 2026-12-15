# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Tables of the assistant: chat history, notices with per-user state, looks, cost baselines
and each person's model connection."""

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class ConversationRow(Base):
    __tablename__ = "assistant_conversations"
    workspace_id = workspace_column()
    user_id = Column(Integer, primary_key=True)
    id = Column(String(64), primary_key=True)
    title = Column(String(120), nullable=False)
    messages = Column(JSON, nullable=False)
    updated_at = Column(DateTime, nullable=False, index=True)


class NoticeRow(Base):
    __tablename__ = "assistant_notices"
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(String(32), primary_key=True)
    kind = Column(String(40), nullable=False)
    key = Column(String(200), nullable=False)
    squad = Column(String(100), nullable=False, index=True)
    severity = Column(String(10), nullable=False)
    status = Column(String(10), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    body = Column(Text, nullable=False)
    evidence = Column(JSON, nullable=False)
    facts = Column(JSON, nullable=False)
    first_seen = Column(DateTime, nullable=False)
    last_seen = Column(DateTime, nullable=False, index=True)
    resolved_at = Column(DateTime, nullable=True)
    __table_args__ = (UniqueConstraint("kind", "key", name="uq_assistant_notice_kind_key"),)


class NoticeStateRow(Base):
    __tablename__ = "assistant_notice_states"
    workspace_id = workspace_column()
    notice_id = Column(String(32), primary_key=True)
    user_id = Column(Integer, primary_key=True)
    state = Column(String(10), nullable=False)
    updated_at = Column(DateTime, nullable=False)


class LookRow(Base):
    __tablename__ = "assistant_looks"
    workspace_id = workspace_column()
    user_id = Column(Integer, primary_key=True)
    type = Column(String(20), nullable=False)  # the avatar; older rows: a retired body
    color = Column(String(7), nullable=False)  # retired, like finish and accessory
    finish = Column(String(10), nullable=False, server_default="flat")
    accessory = Column(String(12), nullable=False, server_default="none")


class CostBaselineRow(Base):
    __tablename__ = "assistant_cost_baselines"
    workspace_id = workspace_column()
    project_id = project_column()
    squad = Column(String(100), primary_key=True)
    stack = Column(String(100), primary_key=True)
    monthly = Column(Float, nullable=False)
    recorded_at = Column(DateTime, nullable=False)


class ModelConnectionRow(Base):
    """One per person, whatever the workspace: a Codex session rotates its refresh token,
    so a second copy would die on the other's first renewal. No RLS for that reason;
    every query names the person."""

    __tablename__ = "assistant_model_connections"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind = Column(String(32), nullable=False)
    model = Column(String(128), nullable=True)
    base_url = Column(String(300), nullable=True)
    sealed_secret = Column(Text, nullable=False)  # Fernet token (SLD_SECRET_VAULT)
    updated_at = Column(DateTime, nullable=False)
