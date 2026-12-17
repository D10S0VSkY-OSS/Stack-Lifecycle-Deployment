# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy.orm import Session

from src.policies.infrastructure import models
from src.shared_kernel.domain.clock import utc_now


def get_policy(db: Session, policy_id: int) -> models.Policy | None:
    row = db.query(models.Policy).filter(models.Policy.id == policy_id).first()
    return row


def list_policies(db: Session, squad: list[str] | None = None) -> list[models.Policy]:
    q = db.query(models.Policy)
    if squad is not None:  # [] is no squad: nothing, never every one
        q = q.filter(models.Policy.squad.in_(squad))
    return q.order_by(models.Policy.id.desc()).all()


def create_run(db: Session, policy_id: int, mode: str, username: str) -> models.PolicyRun:
    row = models.PolicyRun(
        policy_id=policy_id,
        status="PENDING",
        mode=mode,
        username=username,
        created_at=utc_now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def latest_run_per_policy(db: Session, policy_ids: list[int] | None = None) -> dict:
    """The most recent PolicyRun for each policy in ONE query (subquery on
    max(id) + join), so the panel/poll don't make one call per policy (N+1).
    Returns {policy_id: PolicyRun}."""
    from sqlalchemy import func

    sub = db.query(
        models.PolicyRun.policy_id.label("pid"),
        func.max(models.PolicyRun.id).label("mid"),
    )
    if policy_ids:
        sub = sub.filter(models.PolicyRun.policy_id.in_(policy_ids))
    sub = sub.group_by(models.PolicyRun.policy_id).subquery()
    rows = db.query(models.PolicyRun).join(sub, models.PolicyRun.id == sub.c.mid).all()
    return {r.policy_id: r for r in rows}
