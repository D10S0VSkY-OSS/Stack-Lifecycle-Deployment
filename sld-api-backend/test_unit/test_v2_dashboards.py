# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/dashboards (cross-tenant cases live in the suite)."""

import uuid

from src.deploy.infrastructure.models import Deploy
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace

BAR = {"type": "bar", "query": {"metric": "deployments", "dimension": "squad"}}


def test_dashboard_and_chart_lifecycle(acme):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    created = call("alice", "POST", "/dashboards", {"name": "Ops", "project": "team"})
    assert created.status_code == 201, created.text
    board = created.json()
    assert created.headers["location"].endswith(f"/dashboards/{board['id']}")
    assert board["squad"] == "team" and board["editable"]
    path = f"/dashboards/{board['id']}"
    chart = call("alice", "POST", f"{path}/charts", BAR)
    assert chart.status_code == 201, chart.text
    assert call("alice", "PATCH", path, {"name": "Ops 2"}).json()["name"] == "Ops 2"
    assert call("alice", "POST", f"{path}/charts", {"type": "bar"}).status_code == 422
    chart_id = chart.json()["id"]
    assert call("alice", "DELETE", f"{path}/charts/{chart_id}").status_code == 204
    assert call("alice", "DELETE", path).status_code == 204
    assert call("alice", "GET", path).status_code == 404


def test_a_project_reader_sees_its_boards_and_charts_its_data_only(acme, sqlite_db):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    call("alice", "POST", "/projects", {"name": "Other"})
    other = call("alice", "POST", "/dashboards", {"name": "O", "project": "other"}).json()
    mine = call("alice", "POST", "/dashboards", {"name": "T", "project": "team"}).json()
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    bind_workspace(sqlite_db, workspace.id)  # stamps project ids from the squads
    for squad in ("team", "other"):
        sqlite_db.add(
            Deploy(
                name=f"d-{uuid.uuid4().hex[:6]}",
                stack_name="s",
                squad=squad,
                environment="dev",
                username="alice",
            )
        )
    sqlite_db.commit()
    sqlite_db.info.pop(SCOPE)
    acme["grant"]("bob", "auditor", project_id=team["id"])
    listed = [b["id"] for b in call("bob", "GET", "/dashboards").json()["items"]]
    assert mine["id"] in listed and other["id"] not in listed
    assert call("bob", "GET", f"/dashboards/{other['id']}").status_code == 404
    assert not call("bob", "GET", f"/dashboards/{mine['id']}").json()["editable"]
    rows = call("bob", "POST", "/dashboards/chart-data", {"spec": BAR}).json()["rows"]
    assert [r[0] for r in rows] == ["team"]
    every = call("alice", "POST", "/dashboards/chart-data", {"spec": BAR}).json()["rows"]
    assert sorted(r[0] for r in every) == ["other", "team"]


def test_a_reader_cannot_create_or_rename(acme):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    board = call("alice", "POST", "/dashboards", {"name": "T", "project": "team"}).json()
    acme["grant"]("bob", "auditor", project_id=team["id"])
    assert call("bob", "POST", "/dashboards", {"name": "x"}).status_code == 403
    assert call("bob", "PATCH", f"/dashboards/{board['id']}", {"name": "y"}).status_code == 403


def test_a_slug_equal_to_another_projects_legacy_squad_reaches_nothing_of_it(acme, sqlite_db):
    """Project "team" (v2 slug) and a v1 project holding squad "team": distinct rows."""
    from src.dashboards.infrastructure.models import DashboardRow
    from src.shared_kernel.domain.clock import utc_now
    from src.tenancy.infrastructure.models import ProjectRow

    call = acme["call"]
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    legacy = ProjectRow(workspace_id=workspace.id, slug="team-v1", name="v1", legacy_squad="team")
    sqlite_db.add(legacy)
    sqlite_db.flush()
    sqlite_db.add(
        DashboardRow(
            id="legacyboard",
            workspace_id=workspace.id,
            project_id=legacy.id,
            name="v1 board",
            squad="team",
            created_at=utc_now(),
        )
    )
    sqlite_db.commit()
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    assert team["slug"] == "team"
    acme["grant"]("bob", "auditor", project_id=team["id"])
    listed = [b["id"] for b in call("bob", "GET", "/dashboards").json()["items"]]
    assert "legacyboard" not in listed
    assert call("bob", "GET", "/dashboards/legacyboard").status_code == 404
    acme["grant"]("carol", "auditor", project_id=str(legacy.id))
    assert call("carol", "GET", "/dashboards/legacyboard").status_code == 200
