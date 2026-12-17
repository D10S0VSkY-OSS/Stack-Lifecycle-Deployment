# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import deferred

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class Schedule(Base):
    """A recurring action against a deployment, driven by the v2 claim-based
    dispatcher (scales to millions of rows: the tick only touches due rows via
    a (enabled, next_run_at) index + SELECT ... FOR UPDATE SKIP LOCKED).

    This is independent of the legacy APScheduler-based start/destroy schedule
    held on the deployment itself — both can coexist while v2 is validated.
    """

    __tablename__ = "schedules"
    workspace_id = workspace_column()
    project_id = project_column()
    id = Column(Integer, primary_key=True, index=True)
    # Legacy/back-compat: for deploy-targeted schedules this is the deployment id
    # (also mirrored in target_id). Nullable now that schedules can target other
    # things (a governance/cost policy, a cloud account to scan).
    deploy_id = Column(Integer, index=True, nullable=True)
    # What this schedule acts on: deploy | policy | scan_* (domain/actions.py SCAN_KINDS).
    target_kind = Column(String(20), nullable=False, default="deploy")
    # The id of the target (deployment id, policy id, or cloud-account id).
    target_id = Column(Integer, nullable=True)
    # manual = user-created; legacy = auto-synced from a deployment's
    # start_time/destroy_time during the APScheduler->v2 cutover.
    source = Column(String(10), nullable=False, default="manual")
    squad = Column(String(50), nullable=False)
    # deploy: apply|destroy|plan|drift ; policy: custodian ; account: security_scan
    action = Column(String(20), nullable=False)
    cron = Column(String(100), nullable=False)
    # Zona IANA en la que se evalúa el cron modelo de runs programados;
    # next_run_at se guarda SIEMPRE en UTC naive.
    timezone = Column(String(64), nullable=False, default="UTC", server_default="UTC")
    enabled = Column(Boolean, default=True, nullable=False)
    # When this schedule is next due. The dispatcher claims rows where
    # enabled AND next_run_at <= now(), ordered by next_run_at. Nullable como
    # una fila enabled con NULL la cura el self-heal del tick.
    next_run_at = Column(DateTime, nullable=True)
    last_run_at = Column(DateTime, nullable=True)
    last_status = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now)
    updated_at = Column(DateTime, nullable=True)
    # The user the dispatcher acts as (their bindings, in this workspace). Deferred:
    # v1 serialises rows through its own schema, never this column.
    created_by = deferred(Column(Integer, ForeignKey("users.id", ondelete="SET NULL")))

    # Composite index backing the dispatcher's claim query.
    __table_args__ = (Index("ix_schedules_due", "enabled", "next_run_at"),)


class ScheduleRun(Base):
    """IMMUTABLE record of one schedule firing: a snapshot of the definition when it
    fired, the trigger (schedule|manual), the Celery task ref and its lifecycle
    queued -> succeeded | partial | failed | timed_out (partial: a power job where
    some resources failed). Written twice only: on creation and on resolution."""

    __tablename__ = "schedule_runs"
    workspace_id = workspace_column()
    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(
        Integer, ForeignKey("schedules.id", ondelete="CASCADE"), index=True, nullable=False
    )
    trigger = Column(String(10), nullable=False, default="schedule")  # schedule | manual
    status = Column(String(10), nullable=False, default="queued", index=True)
    # Ref del task de celery que ejecuta la acción (la resolución del sweep la
    # consulta en celery_taskmeta); para policies/scans es la ref devuelta.
    task_id = Column(String(155), nullable=True, index=True)
    # Definición congelada al disparar: action/target/cron/timezone/squad.
    snapshot = Column(JSON, nullable=False)
    detail = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.now, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    # The occurrence a dispatcher run stands for (UTC); NULL for manual runs. Unique
    # per schedule: two dispatchers, or a retry, never enqueue the same occurrence.
    due_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_schedule_runs_pending", "status", "created_at"),
        UniqueConstraint("schedule_id", "due_at", name="uq_schedule_run_due"),
    )
