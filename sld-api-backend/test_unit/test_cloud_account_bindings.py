# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cloud account bindings: the database keeps all-projects and a project apart, and a v2
bindings edit keeps a row's legacy squad "*" binding."""

import pytest

from src.cloud_accounts.infrastructure import v1_accounts
from src.tenancy.infrastructure.v1_scope import current_workspace
from test_unit.cloud_seed import seed_account


def test_the_database_refuses_a_project_with_all_projects(v1_db):
    from sqlalchemy.exc import IntegrityError

    account_id = seed_account(v1_db, current_workspace(v1_db), "aws", "data", "dev")
    from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow

    binding = v1_db.query(CloudAccountBindingRow).filter_by(legacy_id=account_id).one()
    binding.all_projects = True  # keeps its project
    with pytest.raises(IntegrityError):
        v1_db.commit()


def test_v2_bindings_edit_keeps_a_squad_star_binding(v1_db):
    from src.cloud_accounts.application.accounts import put_bindings
    from src.cloud_accounts.application.dto import BindingIn
    from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow
    from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
    from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects

    workspace_id = current_workspace(v1_db)
    star = seed_account(v1_db, workspace_id, "aws", "*", "dev")
    binding = v1_db.query(CloudAccountBindingRow).filter_by(legacy_id=star).one()
    scopes = (SqlProjects(v1_db, workspace_id), SqlEnvironments(v1_db, workspace_id))
    repo = SqlCloudAccounts(v1_db, workspace_id)
    out = put_bindings(repo, scopes, str(binding.account_id), [BindingIn(all_projects=True)])
    assert sorted(b.legacy_id for b in out.bindings)[0] == star and len(out.bindings) == 2
    assert v1_accounts.find(v1_db, "aws", star).squad == "*"
