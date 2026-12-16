# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Webhooks of a workspace (RLS): who is told, what is still to be sent, and which
tasks are being watched to know how they end."""

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from config.database import Base
from src.shared_kernel.infrastructure.tenant import workspace_column


class Webhook(Base):
    __tablename__ = "webhooks"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_webhook_name"),)
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    name = Column(String(100), nullable=False)
    kind = Column(String(20), nullable=False)  # a key of destinations.DESTINATIONS
    config = Column(Text, nullable=False)  # sealed JSON: where, and with what credentials
    secret = Column(Text, nullable=True)  # sealed; only a webhook is signed
    template = Column(Text, nullable=True)  # sealed: it can hold a token
    topics = Column(JSON, nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("webhook_id", "event_key", name="uq_webhook_delivery_event"),
        Index("ix_webhook_deliveries_due", "status", "next_attempt_at"),
    )
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    webhook_id = Column(
        Integer, ForeignKey("webhooks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_key = Column(String(250), nullable=False)
    payload = Column(JSON, nullable=False)
    status = Column(String(10), nullable=False, default="pending")  # pending|delivered|failed
    attempts = Column(Integer, nullable=False, default=0)
    next_attempt_at = Column(DateTime, nullable=True)
    response_status = Column(Integer, nullable=True)
    error = Column(String(200), nullable=True)
    created_at = Column(DateTime, nullable=False)


class TaskWatch(Base):
    """A queued task whose end nobody has told yet."""

    __tablename__ = "task_watches"
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    task_id = Column(String(155), nullable=False, unique=True)
    event = Column(JSON, nullable=False)  # its "started" payload
    created_at = Column(DateTime, nullable=False)


class WebhookTrigger(Base):
    """An address outside systems call to run one action, as the user who made it."""

    __tablename__ = "webhook_triggers"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_webhook_trigger_name"),)
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    name = Column(String(100), nullable=False)
    secret = Column(Text, nullable=False)  # sealed
    target_kind = Column(String(10), nullable=False)  # deployment | workflow
    target_id = Column(Integer, nullable=False)
    action = Column(String(20), nullable=False)
    branch = Column(String(200), nullable=True)
    variables = Column(JSON, nullable=False, default=list)  # names a call may set
    enabled = Column(Boolean, nullable=False, default=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False)


class WebhookCall(Base):
    __tablename__ = "webhook_calls"
    __table_args__ = (UniqueConstraint("trigger_id", "call_key", name="uq_webhook_call_key"),)
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    trigger_id = Column(
        Integer, ForeignKey("webhook_triggers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    call_key = Column(String(200), nullable=True)  # none once refused: it may be sent again
    status = Column(String(10), nullable=False)  # running|accepted|ignored|refused
    detail = Column(String(200), nullable=True)
    ref = Column(String(155), nullable=True)  # the task or the workflow run it started
    created_at = Column(DateTime, nullable=False, index=True)
