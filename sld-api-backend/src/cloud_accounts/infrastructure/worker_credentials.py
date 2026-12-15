# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The credentials a job carries to the worker (`secreto`), resolved from the
deployment's workspace, project and environment through the account bindings.

The payload keeps the v1 shape the worker reads: the same fields, each secret
Fernet-encrypted on its own, the GCP keyfile and the custom variables as str(dict).
A keyless AWS account carries no key, only a token SLD signs for this run.
"""

from collections.abc import Callable

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, object_session

from src.cloud_accounts.domain.bindings import pick
from src.cloud_accounts.domain.providers import (
    AWS,
    AZURE,
    CUSTOM,
    GCP,
    KEYLESS,
    KUBE,
    SSH,
    VSPHERE,
    external_id_of,
    subject_of,
    uses_pod_role,
)
from src.cloud_accounts.domain.worker_accounts import (
    AwsWorkerAccount,
    AzureWorkerAccount,
    GcpWorkerAccount,
)
from src.cloud_accounts.infrastructure.issuer import run_issuer
from src.cloud_accounts.infrastructure.legacy_view import LegacyRow, encrypted, row_of
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.pod_role import may_run_pod_role
from src.cloud_accounts.infrastructure.sealing import unseal
from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
from src.shared.security.vault import encrypt
from src.shared_kernel.domain.errors import ForbiddenError, UnavailableError
from src.tenancy.domain.project import ALL_SQUADS
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow
from src.tenancy.infrastructure.v1_scope import current_workspace

_NO_PROJECT = object()
SSH_SECRETS = ("private_key", "passphrase")


def _sealed_payload(*names: str) -> Callable[[LegacyRow], dict]:
    """Settings as stored; each named credential Fernet-encrypted on its own."""

    def payload(row: LegacyRow) -> dict:
        credentials, _ = unseal(row.account.sealed_secret)
        secrets = {name: encrypt(credentials[name]) for name in names if credentials.get(name)}
        extra = encrypted(row).extra_variables
        return dict(row.account.settings) | secrets | ({"extra_variables": extra} if extra else {})

    return payload


PAYLOADS: dict[str, Callable[[LegacyRow], object]] = {
    AWS: lambda row: AwsWorkerAccount.model_validate(encrypted(row)),
    AZURE: lambda row: AzureWorkerAccount.model_validate(encrypted(row)),
    GCP: lambda row: GcpWorkerAccount.model_validate(encrypted(row)),
    CUSTOM: lambda row: {"custom_provider_keyfile_json": str(row.configuration or {})},
    SSH: _sealed_payload(*SSH_SECRETS),
    KUBE: _sealed_payload("token"),
    VSPHERE: _sealed_payload("user", "password"),
}


def _id_of(db: Session, model, legacy, value: str, workspace_id):
    """By the v1 string it stands for, else (made in v2, not yet met by v1) by slug."""
    by_slug = and_(legacy.is_(None), model.slug == value)
    query = db.query(model.id).filter(model.workspace_id == workspace_id)
    found = query.filter(or_(legacy == value, by_slug)).order_by(legacy.is_(None)).first()
    return found[0] if found else None


def _keyless(payload, workspace_id) -> dict:
    issuer = run_issuer()
    if issuer is None:
        raise UnavailableError("keyless accounts need SLD_OIDC_ISSUER_URL", "KEYLESS_DISABLED")
    token = issuer.token(subject_of(workspace_id))
    return payload.model_dump() | {"web_identity_token": token}


def worker_secret(db: Session, provider: str, squad: str, environment: str):
    """Raises NoCloudAccountError (409) when no binding covers the pair."""
    account, binding = resolve_account(db, provider, squad, environment)
    return payload_of(account, binding.legacy_id, squad, environment)


def resolve_account(db: Session, provider: str, squad: str, environment: str):
    """(account, binding) serving the pair in the session's workspace."""
    workspace_id = current_workspace(db)
    accounts = SqlCloudAccounts(db, workspace_id)
    # squad "*" is a squad of its own (v1 matched it literally); an unknown squad has no
    # project, and the sentinel makes sure only an all-projects binding can cover it.
    project_id = (
        None
        if squad == ALL_SQUADS
        else _id_of(db, ProjectRow, ProjectRow.legacy_squad, squad, workspace_id) or _NO_PROJECT
    )
    environment_id = _id_of(
        db, EnvironmentRow, EnvironmentRow.legacy_name, environment, workspace_id
    )
    binding = pick(accounts.bindings_for(provider), project_id, environment_id)
    return accounts.find(str(binding.account_id)), binding


def _guarded_pod_role(account: CloudAccountRow) -> None:
    db = object_session(account)
    credentials, _ = unseal(account.sealed_secret)
    pod_role = uses_pod_role(account.provider, account.mode, account.settings, credentials)
    if pod_role and not may_run_pod_role(db, account.workspace_id):
        raise ForbiddenError(
            "this workspace may not use the worker's pod role", "POD_ROLE_NOT_ALLOWED"
        )


def _with_external_id(payload, workspace_id):
    """Every role SLD assumes for a tenant carries that tenant's ExternalId."""
    if getattr(payload, "role_arn", None):
        return payload.model_dump() | {"external_id": external_id_of(workspace_id)}
    return payload


def payload_of(account: CloudAccountRow, legacy_id=0, squad="", environment=""):
    """An account's credentials in the worker's shape; for keyless, a fresh token."""
    _guarded_pod_role(account)
    payload = PAYLOADS[account.provider](row_of(account, legacy_id, squad, environment))
    if account.mode == KEYLESS:
        return _keyless(payload, account.workspace_id)
    return _with_external_id(payload, account.workspace_id)
