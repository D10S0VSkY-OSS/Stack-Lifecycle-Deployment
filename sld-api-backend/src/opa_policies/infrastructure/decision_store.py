# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Keeps the last policy decision on its deployment row (`deployments.policy_decision`).

Best effort on the read side: the status poll that records a plan-gate refusal
must never break. A create denied at admission has no row yet: its 403 is all.
"""

import logging
from datetime import datetime

from sqlalchemy import JSON, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from src.deploy.infrastructure.models import Deploy
from src.opa_policies.domain.decision_record import PLAN, decision_record, gate_refusal
from src.shared_kernel.domain.clock import utc_iso, utc_now

log = logging.getLogger(__name__)


def record_admission(db: Session, params, record: dict, commit: bool) -> None:
    """On the deployment the job is for (its workspace and state key), if it exists."""
    if not params.state_key:
        return
    db.query(Deploy).filter(
        Deploy.workspace_id == params.workspace_id_uuid, Deploy.state_key == params.state_key
    ).update({Deploy.policy_decision: record}, synchronize_session=False)
    if commit:  # the request is about to fail: keep the reason
        db.commit()


def _newer_on_record(row: Deploy, decided_at: str) -> bool:
    """Polls repeat and admissions follow: an older refusal never overwrites."""
    return (row.policy_decision or {}).get("decided_at", "") >= decided_at


def gate_version(task_args) -> str:
    """The bundle version the job left with (`policy_gate` of its params), if stored."""
    first = task_args[0] if isinstance(task_args, list | tuple) and task_args else None
    return str(first.get("policy_gate") or "") if isinstance(first, dict) else ""


def record_gate_refusal(
    db: Session, task_id: str, message: str, version: str = "", finished=None
) -> None:
    """A failed deploy task whose reason is the plan gate's, dated when the task ended."""
    refusal = gate_refusal(message)
    if refusal is None:
        return
    try:
        row = db.query(Deploy).filter(Deploy.task_id == task_id).first()
        decided_at = utc_iso(finished) if isinstance(finished, datetime) else utc_iso(utc_now())
        if row is None or _newer_on_record(row, decided_at):
            return
        version = version or (row.policy_decision or {}).get("policy_version", "")
        row.policy_decision = decision_record(*refusal, version, PLAN, task_id, decided_at)
        db.commit()
    except Exception:  # noqa: BLE001 - never break the status poll
        log.warning("plan gate refusal of task %s not recorded", task_id, exc_info=True)
        db.rollback()


def add_policy_decision_column(conn: Connection) -> None:
    """Bootstrap step p7_01: the column on an install that predates it (idempotent)."""
    if "policy_decision" in {c["name"] for c in inspect(conn).get_columns("deployments")}:
        return
    column_type = JSON().compile(dialect=conn.dialect)
    conn.execute(text(f"ALTER TABLE deployments ADD COLUMN policy_decision {column_type}"))
