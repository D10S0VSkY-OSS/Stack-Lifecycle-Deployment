# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import cast, func
from sqlalchemy.orm import Session

import src.deploy.domain.entities.deploy as schemas_deploy
import src.deploy.infrastructure.models as models
from src.deploy.domain.power import POWERED_DOWN


def create_new_deploy(
    db: Session,
    deploy: schemas_deploy.DeployCreate,
    stack_branch: str,
    action: str,
    user_id: int,
    squad: str,
    task_id: str,
    username: str,
    workflow_run_id: int | None = None,
    workflow_node_key: str | None = None,
    state_key: str | None = None,
):
    db_deploy = models.Deploy(
        state_key=state_key,
        name=deploy.name,
        stack_name=deploy.stack_name,
        stack_branch=stack_branch,
        environment=deploy.environment,
        tfvar_file=deploy.tfvar_file,
        project_path=deploy.project_path,
        variables=deploy.variables,
        action=action,
        username=username,
        user_id=user_id,
        task_id=task_id,
        start_time=deploy.start_time,
        destroy_time=deploy.destroy_time,
        created_at=datetime.datetime.now(),
        squad=squad,
        # tags are optional and only present on DeployCreate (PlanCreate has none).
        tags=getattr(deploy, "tags", None),
        # Per-deployment Terraform version override (blank/None = stack default).
        tf_version=(getattr(deploy, "tf_version", None) or None),
        # Per-deployment lifecycle webhook (blank/None = none).
        webhook_url=(getattr(deploy, "webhook_url", None) or None),
        # Brownfield import blocks (only present on ImportCreate).
        import_blocks=(getattr(deploy, "import_blocks", None) or None),
        # Workflow provenance (set only when launched by a workflow run).
        workflow_run_id=workflow_run_id,
        workflow_node_key=workflow_node_key,
    )
    try:
        db.add(db_deploy)
        db.commit()
        db.refresh(db_deploy)
        return db_deploy
    except Exception as err:
        raise err


def update_plan(db: Session, deploy_id: int, action: str, task_id: str):
    db_deploy = db.query(models.Deploy).filter(models.Deploy.id == deploy_id).first()

    db_deploy.action = action
    db_deploy.task_id = task_id
    try:
        db.add(db_deploy)
        db.commit()
        db.refresh(db_deploy)
        return db_deploy
    except Exception as err:
        raise err


def relink_workflow_deploy(
    db: Session, deploy_id: int, run_id: int, node_key: str, variables: dict
):
    """A workflow step reuses its deployment on every run: point it at the
    current run and record the variables that run deploys with."""
    db_deploy = db.query(models.Deploy).filter(models.Deploy.id == deploy_id).first()
    db_deploy.workflow_run_id = run_id
    db_deploy.workflow_node_key = node_key
    db_deploy.variables = variables
    db.add(db_deploy)
    db.commit()


def get_deploy_by_id(db: Session, deploy_id: int):
    try:
        return db.query(models.Deploy).filter(models.Deploy.id == deploy_id).first()
    except Exception as err:
        raise err


def cost_summary_by_squad(db: Session, squads: list | None = None) -> list[dict]:
    """Per-squad deployment count + summed estimated monthly spend, computed in
    SQL (GROUP BY) so it scales to any number of deployments — instead of fetching
    a (capped) page and summing in Python. Optionally scoped to `squads`."""
    from sqlalchemy import Numeric

    # cost is a generic JSON column; use the ->> operator (text) then cast, which
    # works on json in Postgres (mirrors `(cost->>'monthly')::numeric`).
    monthly_text = models.Deploy.cost.op("->>")("monthly")
    spend = func.coalesce(func.sum(cast(monthly_text, Numeric)), 0)
    q = db.query(
        models.Deploy.squad.label("squad"),
        func.count(models.Deploy.id).label("deployments"),
        spend.label("spend"),
    )
    if squads is not None:  # [] is no squad: nothing, never every one
        q = q.filter(models.Deploy.squad.in_(squads))
    q = q.group_by(models.Deploy.squad)
    return [
        {"squad": r.squad, "deployments": int(r.deployments or 0), "spend": float(r.spend or 0)}
        for r in q.all()
    ]


def set_approval_requirement(db: Session, deploy_id: int, requires: bool):
    """Toggle whether the deployment needs an Infrastructure-admin approval before
    an apply. Turning it on resets any prior approval."""
    row = db.query(models.Deploy).filter(models.Deploy.id == deploy_id).first()
    if row is not None:
        row.requires_approval = bool(requires)
        if requires:
            row.approved = False
            row.approved_by = None
        db.commit()
        db.refresh(row)
    return row


def set_approved(db: Session, deploy_id: int, approved: bool, approver: str | None):
    row = db.query(models.Deploy).filter(models.Deploy.id == deploy_id).first()
    if row is not None:
        row.approved = bool(approved)
        row.approved_by = approver if approved else None
        db.commit()
        db.refresh(row)
    return row


def count_deploys_by_stack(db: Session, stack_name: str) -> int:
    """How many deployments reference this stack. Used to block deleting a stack
    that is still in use (the DB foreign key isn't reliably present after the
    Postgres migration, so we check explicitly)."""
    try:
        return db.query(models.Deploy).filter(models.Deploy.stack_name == stack_name).count()
    except Exception as err:
        raise err


def set_drift_by_task_id(db: Session, task_id: str, drift: bool) -> None:
    """Persist the outcome of a drift check onto its deployment. Best-effort and
    never raises — it runs from the status-poll path and must not break it."""
    try:
        # A powered-off deployment's zero capacity is not drift: its verdict is not kept.
        awake = models.Deploy.power_status.is_(None) | models.Deploy.power_status.notin_(
            POWERED_DOWN
        )
        db.query(models.Deploy).filter(models.Deploy.task_id == task_id, awake).update(
            {
                models.Deploy.drift: bool(drift),
                models.Deploy.drift_checked_at: datetime.datetime.now(),
            },
            synchronize_session=False,
        )
        db.commit()
    except Exception:
        db.rollback()


def set_cost_by_task_id(db: Session, task_id: str, cost: dict) -> None:
    """Persist the estimated cost from a finished plan onto its deployment.
    Best-effort and idempotent (only fills a still-empty cost), and never raises
    — it runs from the status-poll path and must not break it."""
    try:
        db.query(models.Deploy).filter(models.Deploy.task_id == task_id).filter(
            models.Deploy.cost.is_(None)
        ).update({models.Deploy.cost: cost}, synchronize_session=False)
        db.commit()
    except Exception:
        db.rollback()


def get_deploy_by_task_id(db: Session, task_id: str):
    """Fetch the deployment a task belongs to (for lifecycle eventing). Returns
    None on miss/error — callers run from the best-effort status-poll path."""
    try:
        return db.query(models.Deploy).filter(models.Deploy.task_id == task_id).first()
    except Exception:
        return None


def get_deploy_by_name_squad(db: Session, deploy_name: str, squad: str, environment: str):
    try:
        return (
            db.query(models.Deploy)
            .filter(models.Deploy.name == deploy_name)
            .filter(models.Deploy.squad == squad)
            .filter(models.Deploy.environment == environment)
            .first()
        )
    except Exception as err:
        raise err


def get_all_deploys_by_squad(db: Session, squad: str, skip: int = 0, limit: int = 100):
    try:
        result = []
        for i in squad:
            result.extend(db.query(models.Deploy).filter(models.Deploy.squad == i).all())
        return set(result)
    except Exception as err:
        raise err
