# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import logging
import os

from fastapi import FastAPI

from config.api import settings
from config.database import SessionLocal, engine
from src.assistant.infrastructure.settings import assistant_settings
from src.composition.api_v2 import PREFIX as API_V2
from src.composition.api_v2 import build_v2
from src.composition.database_roles import migrate_and_protect
from src.composition.models import MODELS  # noqa: F401  every table, before the bootstrap
from src.composition.v1_workspace import seed_every_workspace
from src.identity.infrastructure.authz.access import decider_from_env

log = logging.getLogger(__name__)
log.setLevel(logging.DEBUG)

# Not wrapped: the models select workspace_id, so a failed step must stop startup.
schema_engine = migrate_and_protect(engine)


# create_all() never ADDs columns to a pre-existing table, so newly introduced
# columns are added idempotently here (Postgres ADD COLUMN IF NOT EXISTS).
def _ensure_columns():
    from sqlalchemy import text

    statements = [
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS webhook_url VARCHAR(500)",
        "ALTER TABLE workflow_run_nodes ADD COLUMN IF NOT EXISTS outputs JSON",
        "ALTER TABLE workflow_runs ADD COLUMN IF NOT EXISTS action VARCHAR(20) DEFAULT 'apply'",
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS protected BOOLEAN DEFAULT FALSE",
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS requires_approval BOOLEAN DEFAULT FALSE",
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS approved BOOLEAN DEFAULT FALSE",
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS approved_by VARCHAR(50)",
        # Brownfield import: blocks the deployment was created from.
        "ALTER TABLE deployments ADD COLUMN IF NOT EXISTS import_blocks JSON",
        # IRSA support: aws_provider accounts can carry no static keys.
        "ALTER TABLE aws_provider ADD COLUMN IF NOT EXISTS use_irsa BOOLEAN DEFAULT FALSE",
        "ALTER TABLE aws_provider ALTER COLUMN access_key_id DROP NOT NULL",
        "ALTER TABLE aws_provider ALTER COLUMN secret_access_key DROP NOT NULL",
        # IaC engine settings per stack (terragrunt flags, pulumi backend...).
        "ALTER TABLE stacks ADD COLUMN IF NOT EXISTS engine_options JSON",
    ]
    try:
        with schema_engine.begin() as conn:
            for stmt in statements:
                try:
                    conn.execute(text(stmt))
                except Exception:  # noqa: BLE001 — best-effort per statement
                    pass
    except Exception:  # noqa: BLE001 — never block startup over a migration
        pass


_ensure_columns()


def _seed_insight_dashboards():
    """The insight dashboard of each workspace, once; a failure never blocks startup."""
    try:
        seed_every_workspace(SessionLocal)
    except Exception:  # noqa: BLE001
        log.exception("could not seed the insight dashboards")


_seed_insight_dashboards()
# Read the assistant settings at boot: a wrong value fails here, not on the first chat.
assistant_settings()


app = FastAPI(
    title=f"{settings.PROJECT_NAME}",
    description=f"{settings.DESCRIPTION}",
    openapi_url=None,  # the API is /api/v2, with its own /api/v2/docs
    docs_url=None,
    redoc_url=None,
    version=f"{settings.VERSION}",
    # When served behind a reverse proxy under a path prefix (e.g. /sld/api),
    # set SLD_ROOT_PATH so docs/openapi/links resolve correctly. Empty = served at root.
    root_path=os.getenv("SLD_ROOT_PATH", ""),
)

app.state.access = decider_from_env()
app.mount(API_V2, build_v2(access=app.state.access))
