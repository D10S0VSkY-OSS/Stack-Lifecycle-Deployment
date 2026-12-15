# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy.orm import Session

import src.workflows.infrastructure.models as models


def create_run(db: Session, workflow_id, squad, username, variables, action="apply"):
    db_run = models.WorkflowRun(
        workflow_id=workflow_id,
        squad=squad,
        username=username,
        variables=variables or {},
        action=action or "apply",
        status="PENDING",
        created_at=datetime.datetime.now(),
    )
    db.add(db_run)
    db.commit()
    db.refresh(db_run)
    return db_run


def create_node(db: Session, run_id, key, name, status, needs, spec, requires_approval, disabled):
    db_node = models.WorkflowRunNode(
        run_id=run_id,
        key=key,
        name=name,
        status=status,
        needs=needs or [],
        spec=spec or {},
        requires_approval=requires_approval,
        disabled=disabled,
        created_at=datetime.datetime.now(),
    )
    db.add(db_node)
    db.commit()
    db.refresh(db_node)
    return db_node


def get_run(db: Session, run_id: int):
    return db.query(models.WorkflowRun).filter(models.WorkflowRun.id == run_id).first()


def get_run_nodes(db: Session, run_id: int):
    return (
        db.query(models.WorkflowRunNode)
        .filter(models.WorkflowRunNode.run_id == run_id)
        .order_by(models.WorkflowRunNode.id)
        .all()
    )


def get_node(db: Session, run_id: int, key: str):
    return (
        db.query(models.WorkflowRunNode)
        .filter(models.WorkflowRunNode.run_id == run_id)
        .filter(models.WorkflowRunNode.key == key)
        .first()
    )


def save(db: Session):
    db.commit()
