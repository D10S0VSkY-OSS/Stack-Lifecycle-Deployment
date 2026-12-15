# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy.orm import Session

import src.activity_logs.infrastructure.models as models


def create_activity_log(db: Session, username: str, squad: str, action: str):
    db_activity = models.ActivityLogs(
        username=username,
        squad=squad,
        created_at=datetime.datetime.now(),
        action=action,
    )
    try:
        db.add(db_activity)
        db.commit()
        db.refresh(db_activity)
        return db_activity
    except Exception as err:
        raise err
