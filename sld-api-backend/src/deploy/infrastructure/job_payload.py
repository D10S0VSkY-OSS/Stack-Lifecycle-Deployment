# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What every job payload carries about its tenant, stamped once before it leaves.

The worker gets ids, never has to trust names: workspace, project, environment,
the cloud account the credentials came from, the state key and a state token
that opens only that key. The queue is `ws-{slug}` when routing is on.
"""

from sqlalchemy.orm import Session

from config.api import settings
from src.cloud_accounts.infrastructure.worker_credentials import resolve_account
from src.deploy.domain.state_token import mint
from src.shared.contracts.tasks import DeployParams
from src.tenancy.domain.project import ALL_SQUADS
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow, WorkspaceRow
from src.tenancy.infrastructure.v1_scope import current_workspace


def _legacy_id(db: Session, model, column, value: str, workspace_id) -> str:
    found = db.query(model.id).filter(model.workspace_id == workspace_id, column == value).first()
    return str(found[0]) if found else ""


def _account_id(db: Session, params: DeployParams) -> str:
    from src.shared.helpers.get_data import _provider_of

    provider = _provider_of(params.stack_name)
    try:
        account, _ = resolve_account(db, provider, params.squad, params.environment)
    except Exception:  # resolved (and refused) already when its credentials were read
        return ""
    return str(account.id)


def state_token(state_key: str) -> str:
    """Empty when no key is configured: self-hosted keeps the shared token."""
    key = settings.STATE_TOKEN_KEY.encode()
    return mint(key, state_key, settings.STATE_TOKEN_TTL) if key else ""


def stamp(db: Session, params: DeployParams) -> DeployParams:
    workspace_id = current_workspace(db)
    squad = params.squad
    project = (
        ""
        if squad == ALL_SQUADS
        else _legacy_id(db, ProjectRow, ProjectRow.legacy_squad, squad, workspace_id)
    )
    environment = _legacy_id(
        db, EnvironmentRow, EnvironmentRow.legacy_name, params.environment, workspace_id
    )
    return params.model_copy(
        update={
            "workspace_id": str(workspace_id),
            "project_id": project,
            "environment_id": environment,
            "cloud_account_id": _account_id(db, params),
            "state_token": state_token(params.state_key),
            "cost_estimator": cost_estimator(db),
        }
    )


def cost_estimator(db: Session) -> dict[str, str]:
    """Coin's endpoint and key when the platform setting picks it and all three are set;
    the key travels vault-encrypted, as cloud credentials do."""
    from src.appsettings.infrastructure.repositories import resolve
    from src.shared.security.vault import encrypt

    if (resolve(db, "SLD_COST_ESTIMATOR") or "").strip().lower() != "coin":
        return {}
    found = {
        "url": (resolve(db, "SLD_COIN_URL") or "").strip().rstrip("/"),
        "workspace_id": (resolve(db, "SLD_COIN_WORKSPACE_ID") or "").strip(),
        "api_key": (resolve(db, "SLD_COIN_API_KEY") or "").strip(),
    }
    if not all(found.values()):
        return {}
    return found | {"api_key": encrypt(found["api_key"])}


def queue_of(db: Session, params: DeployParams) -> str:
    """`any`, or the workspace's own queue (its dedicated workers) when routing is on."""
    if not settings.TASK_ROUTE:
        return "any"
    return f"ws-{db.get(WorkspaceRow, params.workspace_id_uuid).slug}"
