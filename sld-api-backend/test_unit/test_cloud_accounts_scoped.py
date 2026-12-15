# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A member bound to some projects sees only the cloud accounts bound there (the Kiboop reads
with the asker's rights, so this is also what the Kiboop can see)."""

import uuid

from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow, WorkspaceRow


def _account(db, project_slug: str, name: str, legacy_id: int) -> str:
    workspace = db.query(WorkspaceRow).filter_by(slug="acme").one()
    project = db.query(ProjectRow).filter_by(workspace_id=workspace.id, slug=project_slug).one()
    env = EnvironmentRow(workspace_id=workspace.id, slug=f"e{uuid.uuid4().hex[:5]}", name="dev")
    account = CloudAccountRow(workspace_id=workspace.id, provider="gcp", name=name,
                              mode="credentials", status="ok")  # fmt: skip
    db.add_all([env, account])
    db.flush()
    db.add(CloudAccountBindingRow(workspace_id=workspace.id, account_id=account.id, provider="gcp",
                                  project_id=project.id, environment_id=env.id,
                                  legacy_id=legacy_id))  # fmt: skip
    db.commit()
    return str(account.id)


def _setup(acme, db):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    call("alice", "POST", "/projects", {"name": "Data"})
    mine = _account(db, "team", "team-gcp", 11)
    other = _account(db, "data", "data-gcp", 12)
    role = {"key": "reader2", "name": "R", "permissions": ["cloud-accounts:read"]}
    assert call("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "reader2", project_id=team["id"])
    return mine, other


def test_a_project_reader_lists_only_the_accounts_of_its_projects(acme, sqlite_db):
    _setup(acme, sqlite_db)
    found = acme["call"]("bob", "GET", "/cloud-accounts")
    assert found.status_code == 200, found.text
    assert [a["name"] for a in found.json()["items"]] == ["team-gcp"]


def test_an_account_of_another_project_is_not_found_by_id(acme, sqlite_db):
    mine, other = _setup(acme, sqlite_db)
    assert acme["call"]("bob", "GET", f"/cloud-accounts/{mine}").status_code == 200
    assert acme["call"]("bob", "GET", f"/cloud-accounts/{other}").status_code == 404


def test_the_owner_still_sees_every_account(acme, sqlite_db):
    _setup(acme, sqlite_db)
    names = [a["name"] for a in acme["call"]("alice", "GET", "/cloud-accounts").json()["items"]]
    assert names == ["data-gcp", "team-gcp"]


def test_a_member_without_any_binding_is_refused(acme, sqlite_db):
    _setup(acme, sqlite_db)
    assert acme["call"]("carol", "GET", "/cloud-accounts").status_code == 403
