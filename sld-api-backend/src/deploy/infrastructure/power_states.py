# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What power on needs to restore, per deployment (table `power_states`, RLS).

The worker has no database. A power job's result carries the capacities it read
before scaling to zero; the API learns them from the result backend, either when
someone polls the task or on the dispatcher's tick (`settle_pending`), so a power
off nobody watches still saves them before its result expires.
"""

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from config.database import Base
from src.deploy.domain.power import POWER_ACTIONS, POWER_STATUSES, UNKNOWN, merge_saved
from src.deploy.infrastructure.models import Deploy
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.infrastructure.tenant import workspace_column

_FINISHED = frozenset({"SUCCESS", "FAILURE", "REVOKED"})


class PowerStateRow(Base):
    __tablename__ = "power_states"
    id = Column(Integer, primary_key=True)
    workspace_id = workspace_column()
    deployment_id = Column(
        Integer, ForeignKey("deployments.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    # resource address -> capacities read live before power off (min_size, desired...)
    saved = Column(JSON, nullable=False, default=dict)
    # the power job not learned yet, and its action
    pending_task_id = Column(String(155), nullable=True, index=True)
    pending_action = Column(String(20), nullable=True)
    # outcome per resource of the last finished power job
    last_result = Column(JSON, nullable=True)
    updated_at = Column(DateTime, nullable=True)


def add_power_status_column(conn: Connection) -> None:
    """Bootstrap step p8_05: deployments.power_status on an install that predates it."""
    if "power_status" in {c["name"] for c in inspect(conn).get_columns("deployments")}:
        return
    conn.execute(text("ALTER TABLE deployments ADD COLUMN power_status VARCHAR(10)"))


def _row(db: Session, deployment_id: int) -> PowerStateRow:
    found = db.query(PowerStateRow).filter_by(deployment_id=deployment_id).first()
    if found is None:
        workspace_id = db.get(Deploy, deployment_id).workspace_id  # the deployment's, always
        found = PowerStateRow(deployment_id=deployment_id, workspace_id=workspace_id, saved={})
        db.add(found)
    return found


def saved_of(db: Session, deployment_id: int) -> dict:
    found = db.query(PowerStateRow).filter_by(deployment_id=deployment_id).first()
    return dict(found.saved or {}) if found else {}


def record_pending(db: Session, deployment_id: int, action: str, task_id: str) -> None:
    """The job just sent: learned once it finishes."""
    row = _row(db, deployment_id)
    row.pending_task_id, row.pending_action, row.updated_at = task_id, action, utc_now()
    db.commit()


def _power_of(result) -> dict | None:
    power = result.get("power") if isinstance(result, dict) else None
    return power if isinstance(power, dict) else None


def learn(db: Session, task_id: str, state: str, result) -> bool:
    """Store what a finished power job reports; idempotent (only its pending row)."""
    row = db.query(PowerStateRow).filter_by(pending_task_id=task_id).first()
    if row is None or state not in _FINISHED:
        return False
    power = _power_of(result) or {}
    status = power.get("status")
    row.saved = merge_saved(row.saved, power.get("saved"))
    row.last_result = power.get("resources")
    row.pending_task_id, row.pending_action, row.updated_at = None, None, utc_now()
    deploy = db.get(Deploy, row.deployment_id)
    if deploy is not None:
        deploy.power_status = status if status in POWER_STATUSES else UNKNOWN
    db.commit()
    return True


def settle_pending(db: Session, read_task) -> int:
    """Learn every finished power job of the session's workspace (dispatcher tick)."""
    rows = db.query(PowerStateRow).filter(PowerStateRow.pending_task_id.isnot(None)).all()
    learned = 0
    for task_id in [row.pending_task_id for row in rows]:
        outcome = read_task(task_id)
        learned += learn(db, task_id, outcome.state, outcome.result)
    return learned


def settle_one(db: Session, deployment_id: int, read_task) -> bool:
    """Learn the deployment's previous power job before a new one replaces it, so
    its saved capacities are kept even if nobody polled it and no tick ran yet."""
    found = db.query(PowerStateRow).filter_by(deployment_id=deployment_id).first()
    if found is None or found.pending_task_id is None:
        return False
    outcome = read_task(found.pending_task_id)
    return learn(db, found.pending_task_id, outcome.state, outcome.result)


def forget_after(db: Session, deployment_id: int, action: str) -> None:
    """An apply re-asserts the declared sizes and a destroy removes everything:
    the power status is no longer known (apply) or meaningful (destroy)."""
    deploy = db.get(Deploy, deployment_id)
    if deploy is None or deploy.power_status is None or action in POWER_ACTIONS:
        return
    deploy.power_status = UNKNOWN if action == "apply" else None
    if action == "destroy":
        db.query(PowerStateRow).filter_by(deployment_id=deployment_id).delete()
    db.commit()
