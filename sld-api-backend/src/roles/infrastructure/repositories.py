# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy.orm import Session

import src.roles.infrastructure.models as models
from src.identity.domain.legacy_roles import RETIRED_ROLE_KEYS
from src.identity.infrastructure import v1_sync
from src.identity.infrastructure.role_rollout import lock_role_catalogue
from src.roles.domain.entities.roles import BUILTIN_ROLES


def seed_builtin_roles(db: Session) -> None:
    """Insert any missing built-in roles (idempotent). Leaves existing rows — so
    an admin's edits to a built-in label/caps are preserved across restarts."""
    try:
        existing = {r.key for r in db.query(models.Role).all()}
        for r in BUILTIN_ROLES:
            if r["key"] not in existing:
                db.add(
                    models.Role(
                        key=r["key"],
                        label=r["label"],
                        description=r.get("description"),
                        capabilities=r["capabilities"],
                        builtin=True,
                        created_at=datetime.datetime.now(),
                    )
                )
        db.commit()
    except Exception:
        db.rollback()


def get_all_roles(db: Session):
    # A replica still on the old code may seed a retired key again: never list it.
    retired = models.Role.key.in_(RETIRED_ROLE_KEYS)
    return (
        db.query(models.Role)
        .filter(~retired)
        .order_by(models.Role.builtin.desc(), models.Role.label.asc())
        .all()
    )


def get_role_by_id(db: Session, role_id: int):
    return db.query(models.Role).filter(models.Role.id == int(role_id)).first()


def get_role_by_key(db: Session, key: str):
    return db.query(models.Role).filter(models.Role.key == key).first()


def create_role(db: Session, role):
    lock_role_catalogue(db.connection())  # no v1 role write between its checks and commit
    row = models.Role(
        key=role.key,
        label=role.label,
        description=role.description,
        capabilities=role.capabilities or [],
        builtin=False,
        created_at=datetime.datetime.now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def update_role(db: Session, role_id: int, role):
    lock_role_catalogue(db.connection())
    row = get_role_by_id(db, role_id)
    if row is None:
        return None
    if role.label is not None:
        row.label = role.label
    if role.description is not None:
        row.description = role.description
    if role.capabilities is not None:
        row.capabilities = role.capabilities
    row.updated_at = datetime.datetime.now()
    db.add(row)
    db.commit()
    db.refresh(row)
    v1_sync.resync_role(db, row.key)
    return row


def delete_role_by_id(db: Session, role_id: int) -> None:
    lock_role_catalogue(db.connection())
    row = get_role_by_id(db, role_id)
    key = row.key if row is not None else None
    db.query(models.Role).filter(models.Role.id == int(role_id)).delete()
    db.commit()
    if key is not None:
        v1_sync.resync_role(db, key, deleted=True)
