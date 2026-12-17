# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime
import logging
import sys

from sqlalchemy import exc, text
from sqlalchemy.orm import Session

import src.users.domain.users as schemas
import src.users.infrastructure.models as models
from config.api import settings
from src.assistant.infrastructure import mcp_tokens
from src.identity.infrastructure import v1_access, v1_sync
from src.identity.infrastructure.role_rollout import stored_role_keys
from src.shared.security.vault import get_password_hash

logging.getLogger("uvicorn.error").propagate = False
logging.basicConfig(stream=sys.stdout, level=logging.INFO)

hashing_passwd = get_password_hash
FIRST_USER_LOCK = 0x534C44555352  # "SLDUSR"


def is_active(db: Session, user: schemas.UserCreate) -> bool:
    try:
        return user.is_active
    except Exception as err:
        raise err


def is_superuser(db: Session, user: schemas.UserCreate) -> bool:
    """Owner or devops in the request's workspace (Casbin); no workspace, no rights."""
    return v1_access.is_superuser(db, user)


def is_master(db: Session, user: schemas.UserCreate) -> bool:
    """Owner of the request's workspace (Casbin); no workspace, no rights."""
    return v1_access.is_owner(db, user)


def is_v1_master(db: Session, user: schemas.UserCreate) -> bool:
    """Owner or v1 admin-capability holder: users list, integrations, activity."""
    return v1_access.is_v1_master(db, user)


def is_global_v1_master(db: Session, user: schemas.UserCreate) -> bool:
    """is_v1_master in default only: settings are global rows."""
    return v1_access.is_global_v1_master(db, user)


def is_pending(db: Session, user: schemas.UserCreate) -> bool:
    """A self-registered user awaiting an admin to grant a role and squad(s)."""
    try:
        return "pending" in set(user.role)
    except Exception as err:
        raise err


def get_user_by_username(db: Session, username: str):
    try:
        return db.query(models.User).filter(models.User.username == username).first()
    except Exception as err:
        raise err


def get_user_by_id(db: Session, id: int):
    try:
        # `id` may arrive as a string (the JWT `sub`). Postgres won't coerce
        # str->int in a comparison the way MySQL did, so cast explicitly.
        return db.query(models.User).filter(models.User.id == int(id)).first()
    except TypeError, ValueError:
        return None
    except Exception as err:
        raise err


def has_users(db: Session) -> bool:
    return db.query(models.User.id).first() is not None


def lock_first_user(db: Session) -> None:
    """Two setups at once: the second waits for the first, then finds its user."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": FIRST_USER_LOCK})


def create_init_user(db: Session, username: str, password: str):
    db_user = models.User(
        username=username,
        fullname=settings.INIT_USER["fullname"]
        if username == settings.INIT_USER["username"]
        else username,
        email=settings.INIT_USER.get("email"),
        squad=["*"],
        role=stored_role_keys(db.connection(), ["owner"]),
        is_active=True,
        created_at=datetime.datetime.now(),
        password=hashing_passwd(password),
    )
    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    except Exception as err:
        raise err


def create_user(db: Session, user: schemas.UserCreate):
    db_user = models.User(**user.dict())
    # user.role holds the keys the handler checked (v1_access.stored_roles): as given.
    db_user.password = hashing_passwd(user.password)
    db_user.created_at = datetime.datetime.now()
    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    except exc.IntegrityError as err:
        raise ValueError(str(err.__dict__["orig"]))
    except Exception as err:
        raise err


def update_user(db: Session, user_id: int, user: schemas.UserUpdate):
    # Coerce to int: PostgreSQL won't compare integer id == varchar (the id may
    # arrive as a string from the path param / JWT sub), unlike MySQL.
    db_user = db.query(models.User).filter(models.User.id == int(user_id)).first()
    db_user.updated_at = datetime.datetime.now()
    previous_roles = db_user.role  # as stored: sync_member reads it with as_list
    check_None = [None, "", "string"]
    if user.password not in check_None:
        db_user.password = hashing_passwd(user.password)
    if user.username not in check_None:
        db_user.username = user.username
    if user.email not in check_None:
        db_user.email = user.email
    if user.fullname not in check_None:
        db_user.fullname = user.fullname
    if user.squad not in check_None:
        db_user.squad = user.squad
    if user.role not in check_None:
        db_user.role = user.role  # already the checked, stored keys (stored_roles)
    if user.is_active not in check_None:
        db_user.is_active = user.is_active
    if db_user.is_active is False:  # a deactivated user's MCP tokens die at once
        mcp_tokens.revoke_all_of(db.connection(), db_user.id)
    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        v1_sync.resync_user(db, db_user, previous_roles)
        return db_user
    except Exception as err:
        raise err


def password_reset(db: Session, user_id: int, password: schemas.PasswordReset):
    db_user = db.query(models.User).filter(models.User.id == int(user_id)).first()
    db_user.updated_at = datetime.datetime.now()

    check_None = [None, "", "string"]
    if password not in check_None:
        db_user.password = hashing_passwd(password.passwd)
    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    except Exception as err:
        raise err


def delete_user_by_id(db: Session, id: int):
    db.query(models.User).filter(models.User.id == int(id)).delete()
    try:
        db.commit()
        return {id: "deleted"}
    except Exception as err:
        raise err


def delete_user_by_name(db: Session, username: str):
    db.query(models.User).filter(models.User.username == username).delete()
    try:
        db.commit()
        return {username: "deleted"}
    except Exception as err:
        raise err


# --- API keys ---------------------------------------------------------------
import hashlib  # noqa: E402
import secrets  # noqa: E402


def hash_api_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def create_api_key(db: Session, user_id: int, name: str) -> tuple[models.ApiKey, str]:
    raw = "sld_" + secrets.token_urlsafe(32)
    db_key = models.ApiKey(
        user_id=user_id,
        name=name,
        prefix=raw[:12],
        key_hash=hash_api_key(raw),
        created_at=datetime.datetime.now(),
    )
    db.add(db_key)
    db.commit()
    db.refresh(db_key)
    return db_key, raw


def get_api_key_by_hash(db: Session, raw: str):
    return (
        db.query(models.ApiKey)
        .filter(models.ApiKey.key_hash == hash_api_key(raw))
        .filter(models.ApiKey.revoked == False)  # noqa: E712
        .first()
    )


def revoke_api_key(db: Session, user_id: int, key_id: int):
    key = (
        db.query(models.ApiKey)
        .filter(models.ApiKey.id == key_id, models.ApiKey.user_id == user_id)
        .first()
    )
    if key is None:
        return None
    key.revoked = True
    db.commit()
    return key


def touch_api_key(db: Session, key: models.ApiKey):
    try:
        key.last_used_at = datetime.datetime.now()
        db.commit()
    except Exception:
        db.rollback()
