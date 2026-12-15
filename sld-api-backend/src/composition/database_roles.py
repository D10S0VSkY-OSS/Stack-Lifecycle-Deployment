# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Two DSNs: the owner migrates and sets up row-level security, the app role serves.

SLD_DB_OWNER_URL set: bootstrap as the owner, then the app role (the user of the
normal DSN) gets its grants and every tenant table its policy. Unset: one DSN,
RLS off with a warning (self-hosted); layers 1 and 2 still isolate. SaaS mode
refuses to start without it.
"""

import logging
import os

from sqlalchemy import Engine, create_engine

from config.api import settings
from src.tenancy.infrastructure.bootstrap import tenancy_bootstrap
from src.tenancy.infrastructure.rls import RlsSetupError, ensure_rls

log = logging.getLogger(__name__)


def migrate_and_protect(app_engine: Engine) -> Engine:
    """Answers the engine later schema fixes must use (the owner when there is one)."""
    owner_url = os.getenv("SLD_DB_OWNER_URL", "").strip()
    if not owner_url:
        if settings.SAAS_MODE:
            raise RlsSetupError("SLD_SAAS_MODE needs SLD_DB_OWNER_URL (row-level security)")
        log.warning("SLD_DB_OWNER_URL unset: row-level security is off (single DSN)")
        tenancy_bootstrap(app_engine)
        return app_engine
    owner = create_engine(owner_url, pool_pre_ping=True)
    tenancy_bootstrap(owner)
    with owner.begin() as conn:
        ensure_rls(conn, app_engine.url)
    log.info("row-level security on for %s", app_engine.url.username)
    return owner
