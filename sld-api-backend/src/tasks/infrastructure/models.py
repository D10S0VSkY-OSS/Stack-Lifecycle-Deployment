# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import Column, DateTime, Integer, LargeBinary, Sequence, String, Text

from config.database import Base
from src.shared_kernel.infrastructure.tenant import project_column, workspace_column


class Tasks(Base):
    __tablename__ = "tasks"
    workspace_id = workspace_column()
    project_id = project_column()
    task_id = Column(String(300), primary_key=True)
    task_name = Column(String(100))
    user_id = Column(Integer)
    deploy_id = Column(Integer)
    username = Column(String(50), nullable=False)
    squad = Column(String(50), nullable=False)
    action = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.now())


class CeleryTaskMeta(Base):
    __tablename__ = "celery_taskmeta"
    # Celery's DB backend inserts the id via nextval('task_id_sequence'). On Postgres
    # a bare autoincrement creates a *different* sequence (celery_taskmeta_id_seq), so
    # Celery's INSERT fails with 'relation "task_id_sequence" does not exist' and task
    # results never persist (deploys/imports hang). Bind the same named sequence so
    # create_all() provisions it. (MySQL ignored this — AUTO_INCREMENT, no sequences.)
    id = Column(Integer, Sequence("task_id_sequence"), primary_key=True, autoincrement=True)
    task_id = Column(String(155), unique=True)
    status = Column(String(50))
    result = Column(LargeBinary)
    date_done = Column(DateTime)
    traceback = Column(Text)
    name = Column(String(155))
    args = Column(LargeBinary)
    kwargs = Column(LargeBinary)
    worker = Column(String(155))
    retries = Column(Integer)
    queue = Column(String(155))
