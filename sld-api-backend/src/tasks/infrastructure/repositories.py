# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy.orm import Session

import src.tasks.infrastructure.models as models


def create_task(
    db: Session,
    task_id: str,
    task_name: str,
    user_id: int,
    deploy_id: int,
    username: str,
    squad: str,
    action: str,
):
    db_task = models.Tasks(
        task_id=task_id,
        task_name=task_name,
        user_id=user_id,
        deploy_id=deploy_id,
        username=username,
        squad=squad,
        created_at=datetime.datetime.now(),
        action=action,
    )
    try:
        db.add(db_task)
        db.commit()
        db.refresh(db_task)
        return db_task
    except Exception as err:
        raise err


def delete_celery_task_meta_by_task_id(db: Session, task_id: str):
    try:
        db_task_meta = (
            db.query(models.CeleryTaskMeta).filter(models.CeleryTaskMeta.task_id == task_id).first()
        )
        if db_task_meta is not None:
            db.delete(db_task_meta)
            db.commit()
            return True
        else:
            return False
    except Exception as err:
        raise err
