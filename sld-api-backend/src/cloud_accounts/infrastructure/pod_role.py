# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who may deploy with the worker's own AWS identity (its IRSA pod role).

That role is the platform's, not a tenant's: a workspace using it could act as SLD
or assume any role SLD can reach. Only the operator opens it, per workspace, with
SLD_ALLOW_IRSA_WORKSPACES (workspace ids, comma-separated; empty by default). Ids,
never slugs: a slug can be renamed away and taken by another workspace. The
default workspace keeps the IRSA accounts it had before workspaces existed.
"""

import os

from sqlalchemy.orm import Session

from src.tenancy.infrastructure import legacy_rows

ALLOWLIST_ENV = "SLD_ALLOW_IRSA_WORKSPACES"


def _allowlist() -> frozenset[str]:
    return frozenset(p.strip() for p in os.getenv(ALLOWLIST_ENV, "").split(",") if p.strip())


def allowlisted(workspace_id) -> bool:
    return str(workspace_id) in _allowlist()


def may_run_pod_role(db: Session, workspace_id) -> bool:
    """Allowlisted, or the default workspace (where migrated v1 IRSA accounts live)."""
    default = legacy_rows.default_workspace_id(db.connection())
    return workspace_id == default or allowlisted(workspace_id)
