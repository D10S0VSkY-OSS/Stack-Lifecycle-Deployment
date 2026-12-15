# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/tasks: visible where the deployment's project is."""

import pytest

from src.tasks.infrastructure.http import routes
from src.tasks.infrastructure.models import Tasks
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace


@pytest.fixture
def tasks(acme, sqlite_db, monkeypatch):
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    bind_workspace(sqlite_db, workspace.id)  # squad strings become projects on write
    for task_id, squad in (("t-team", "team"), ("t-other", "other")):
        sqlite_db.add(
            Tasks(task_id=task_id, task_name=task_id, username="alice", squad=squad, action="Plan")
        )
    sqlite_db.commit()
    sqlite_db.info.pop(SCOPE)
    team = sqlite_db.get(Tasks, "t-team").project_id
    monkeypatch.setattr(
        routes, "observe_task", lambda _db, _id: {"result": {"state": "SUCCESS", "module": "ok"}}
    )
    return {"team": str(team)}


def test_owner_sees_every_task_with_its_state(acme, tasks):
    listed = acme["call"]("alice", "GET", "/tasks?limit=1").json()
    assert len(listed["items"]) == 1 and listed["next_cursor"]
    rest = acme["call"]("alice", "GET", f"/tasks?cursor={listed['next_cursor']}").json()
    ids = {listed["items"][0]["id"], rest["items"][0]["id"]}
    assert ids == {"t-team", "t-other"} and rest["next_cursor"] is None
    got = acme["call"]("alice", "GET", "/tasks/t-team").json()
    assert got["state"] == "SUCCESS" and got["output"] == "ok"


def test_a_project_binding_reaches_its_tasks_only(acme, tasks):
    acme["grant"]("bob", "developer", project_id=tasks["team"])
    listed = acme["call"]("bob", "GET", "/tasks").json()
    assert [t["id"] for t in listed["items"]] == ["t-team"]
    assert acme["call"]("bob", "GET", "/tasks/t-other").status_code == 404
    assert acme["call"]("bob", "GET", "/tasks/t-other/logs").status_code == 404
