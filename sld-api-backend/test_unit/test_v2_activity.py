# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/activity: workspace-wide readers only, keyset newest first."""

from src.activity_logs.infrastructure.models import ActivityLogs
from src.tenancy.infrastructure.models import WorkspaceRow


def test_activity_pages_and_needs_a_workspace_wide_reader(acme, sqlite_db):
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    for action in ("one", "two", "three"):
        sqlite_db.add(
            ActivityLogs(workspace_id=workspace.id, username="alice", squad=[], action=action)
        )
    sqlite_db.commit()
    first = acme["call"]("alice", "GET", "/activity?limit=2").json()
    assert [a["action"] for a in first["items"]] == ["three", "two"]
    rest = acme["call"]("alice", "GET", f"/activity?cursor={first['next_cursor']}").json()
    assert [a["action"] for a in rest["items"]] == ["one"] and rest["next_cursor"] is None
    assert acme["call"]("alice", "GET", "/activity?username=bob").json()["items"] == []
    assert acme["call"]("bob", "GET", "/activity").status_code == 403
