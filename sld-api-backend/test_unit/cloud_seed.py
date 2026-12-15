# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Seed a v1 provider row (an account plus one binding) straight into a workspace."""

from src.cloud_accounts.infrastructure import v1_accounts
from src.cloud_accounts.infrastructure.legacy_view import LegacyRow
from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace

# AWS rows get keys unless a test says otherwise: a keyless one is the pod role.
AWS_KEYS = {"access_key_id": "AKIASEED", "secret_access_key": "seed-secret"}


def seed_account(db, workspace_id, provider: str, squad: str, environment: str, **fields):
    """The new row's v1 id; the session keeps whatever scope it had."""
    if provider == "aws" and not fields.get("use_irsa"):
        fields = AWS_KEYS | fields
    before = db.info.get(SCOPE)
    bind_workspace(db, workspace_id)
    try:
        row = LegacyRow(id=0, squad=squad, environment=environment, **fields)
        return v1_accounts.create(db, provider, row).id
    finally:
        db.info.pop(SCOPE, None) if before is None else db.info.update({SCOPE: before})
