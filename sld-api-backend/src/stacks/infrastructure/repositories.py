# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import src.stacks.domain.stacks as schemas
import src.stacks.infrastructure.models as models


def create_new_stack(
    db: Session,
    stack: schemas.StackCreate,
    user_id: str,
    username: str,
    task_id: str,
    var_json: str,
    var_list: str,
    squad_access: str,
):
    db_stack = models.Stack(
        stack_name=stack.stack_name,
        git_repo=stack.git_repo,
        iac_type=stack.iac_type,
        tf_version=stack.tf_version,
        engine_options=stack.engine_options or {},
        project_path=stack.project_path,
        description=stack.description,
        icon_path=stack.icon_path,
        icon=stack.icon,
        requires_admin_approval=bool(getattr(stack, "requires_admin_approval", False)),
        branch=stack.branch,
        user_id=user_id,
        username=username,
        created_at=datetime.datetime.now(),
        var_json=var_json,
        var_list=var_list,
        tags=stack.tags,
        squad_access=squad_access,
        task_id=task_id,
    )
    try:
        db.add(db_stack)
        db.commit()
        db.refresh(db_stack)
        return db_stack
    except IntegrityError:
        raise HTTPException(status_code=409, detail="The stack name already exist")
    except Exception as err:
        raise err


def update_stack(
    db: Session,
    stack: schemas.StackCreate,
    stack_id: int,
    user_id: int,
    username: str,
    task_id: str,
    var_json: str,
    var_list: str,
    squad_access: str,
):
    db_stack = db.query(models.Stack).filter(models.Stack.id == stack_id).first()

    db_stack.user_id = user_id
    db_stack.username = username
    db_stack.task_id = task_id
    db_stack.var_json = var_json
    db_stack.var_list = var_list
    db_stack.tags = stack.tags
    db_stack.icon_path = stack.icon_path
    db_stack.icon = stack.icon
    db_stack.requires_admin_approval = bool(getattr(stack, "requires_admin_approval", False))
    db_stack.updated_at = datetime.datetime.now()
    db_stack.stack_name = stack.stack_name
    db_stack.git_repo = stack.git_repo
    db_stack.branch = stack.branch
    db_stack.iac_type = stack.iac_type
    db_stack.tf_version = stack.tf_version
    # Clients that predate engine options (the dashboard form) must not wipe them.
    if "engine_options" in stack.model_fields_set:
        db_stack.engine_options = stack.engine_options or {}
    db_stack.project_path = stack.project_path
    db_stack.description = stack.description
    db_stack.squad_access = squad_access
    try:
        db.add(db_stack)
        db.commit()
        db.refresh(db_stack)
        return db_stack
    except Exception as err:
        raise err


def get_stack_by_name(db: Session, stack_name: str):
    try:
        return db.query(models.Stack).filter(models.Stack.stack_name == stack_name).first()
    except Exception as err:
        raise err
