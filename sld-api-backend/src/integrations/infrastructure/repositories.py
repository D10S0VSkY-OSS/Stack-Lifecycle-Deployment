# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


from sqlalchemy.orm import Session

import src.integrations.infrastructure.models as models
from src.shared.security.vault import (
    decrypt,
)
from src.tenancy.infrastructure.v1_scope import current_workspace


def _rows(db: Session):
    """Integrations of the session's workspace, named explicitly: these rows carry
    credentials, so an unbound session raises instead of reading every tenant's."""
    return db.query(models.Integration).filter(
        models.Integration.workspace_id == current_workspace(db)
    )


def get_all_integrations(db: Session):
    try:
        return _rows(db).all()
    except Exception as err:
        raise err


def get_integration_by_id(db: Session, integration_id: int):
    try:
        return _rows(db).filter(models.Integration.id == integration_id).first()
    except Exception as err:
        raise err


def get_decrypted_credentials(db: Session, integration_id: int) -> dict | None:
    """Return the integration with its secret material decrypted (for the
    connection test and for injecting git tokens into deploys). Never exposed
    directly through the API responses."""
    row = get_integration_by_id(db, integration_id)
    if row is None:
        return None
    return {
        "id": row.id,
        "name": row.name,
        "provider": row.provider,
        "base_url": row.base_url,
        "username": row.username,
        "token": decrypt(row.token),
        "squad": row.squad,
        "extra": {key: decrypt(value) for key, value in (row.extra or {}).items()},
    }
