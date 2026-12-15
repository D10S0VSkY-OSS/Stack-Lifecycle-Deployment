# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cloud accounts belong to one workspace: v1 reads, writes and the credential lookup a
deployment makes (by its workspace, squad and environment) never cross it."""

import asyncio
import uuid

import pytest

from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.shared.helpers.get_data import check_prefix
from src.shared.security.vault import decrypt
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import WorkspaceScopeError, bind_workspace
from test_unit.cloud_seed import seed_account


@pytest.fixture
def two_accounts(sqlite_sessions):
    """Workspaces a and b, each with an AWS account for squad1/prod."""
    db = sqlite_sessions()
    ids = {name: uuid.uuid4() for name in ("a", "b")}
    for name, workspace_id in ids.items():
        db.add(WorkspaceRow(id=workspace_id, slug=name, name=name))
        db.commit()
        seed_account(db, workspace_id, "aws", "squad1", "prod", access_key_id=f"AKIA-{name}")
    db.close()
    return ids


def _scoped(sqlite_sessions, workspace_id):
    db = sqlite_sessions()
    bind_workspace(db, workspace_id)
    return db


def test_the_credentials_of_a_deployment_come_from_its_workspace(sqlite_sessions, two_accounts):
    for name, workspace_id in two_accounts.items():
        db = _scoped(sqlite_sessions, workspace_id)
        found = asyncio.run(check_prefix(db, "aws-vpc", "prod", "squad1"))
        assert decrypt(found.access_key_id) == f"AKIA-{name}"
        db.close()


def test_v1_never_sees_or_changes_another_workspace_account(sqlite_sessions, two_accounts):
    db = _scoped(sqlite_sessions, two_accounts["a"])
    assert db.query(CloudAccountRow).count() == 1
    db.query(CloudAccountRow).delete()
    db.commit()
    db.close()
    other = _scoped(sqlite_sessions, two_accounts["b"])
    assert other.query(CloudAccountRow).count() == 1
    stray = CloudAccountRow(
        workspace_id=two_accounts["a"], provider="aws", name="x", mode="credentials", status="x"
    )
    other.add(stray)
    with pytest.raises(WorkspaceScopeError):
        other.flush()
    other.close()
