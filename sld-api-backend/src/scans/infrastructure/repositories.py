# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy.orm import Session

import src.scans.infrastructure.models as models
from src.shared_kernel.domain.clock import utc_now


def create_scan(
    db: Session,
    provider,
    account_id,
    squad,
    environment,
    username,
    scanner="cloud",
    target=None,
):
    row = models.ScanResult(
        provider=provider,
        account_id=account_id,
        scanner=scanner,
        target=target,
        squad=squad,
        environment=environment,
        status="PENDING",
        username=username,
        created_at=utc_now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_all_scans(db: Session, skip: int = 0, limit: int = 500):
    return (
        db.query(models.ScanResult)
        .order_by(models.ScanResult.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
