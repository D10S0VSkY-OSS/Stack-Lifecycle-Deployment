# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A deployment's state in /api/v2: outputs and resources masked, lock, scope outputs,
dropping a stuck task (cross-tenant cases live in the suite)."""

import uuid

import pytest

from src.deploy.application.state_view import MASK, summary
from src.deploy.infrastructure.remote_state import HttpRemoteState
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks
from test_unit.test_v2_deployments import deployment, queued  # noqa: F401  (fixtures)

STATE = {
    "outputs": {
        "bucket": {"value": "logs", "type": "string"},
        "password": {"value": "hunter2", "type": "string", "sensitive": True},
    },
    "resources": [
        {
            "mode": "managed",
            "type": "aws_db_instance",
            "name": "main",
            "provider": 'provider["registry.terraform.io/hashicorp/aws"]',
            "instances": [
                {
                    "attributes": {"id": "db-1", "password": "hunter2"},
                    "sensitive_attributes": [[{"type": "get_attr", "value": "password"}]],
                }
            ],
        },
        {"mode": "data", "type": "aws_region", "name": "here", "instances": [{}]},
    ],
}


@pytest.fixture
def remote(monkeypatch):
    calls = []
    monkeypatch.setattr(HttpRemoteState, "read", lambda self, key: STATE)
    monkeypatch.setattr(HttpRemoteState, "lock", lambda self, key: calls.append(("lock", key)))
    monkeypatch.setattr(HttpRemoteState, "unlock", lambda self, key: calls.append(("unlock", key)))
    return calls


def test_outputs_and_state_never_show_a_secret(acme, deployment, remote):  # noqa: F811
    call, path = acme["call"], f"/deployments/{deployment.id}"
    outputs = call("alice", "GET", f"{path}/outputs").json()["outputs"]
    assert outputs["bucket"]["value"] == "logs"
    assert outputs["password"] == {"value": MASK, "type": "string", "sensitive": True}
    state = call("alice", "GET", f"{path}/state")
    assert "hunter2" not in state.text
    assert state.json()["resources"] == [
        {
            "address": "aws_db_instance.main",
            "type": "aws_db_instance",
            "name": "main",
            "provider": "aws",
            "id": "db-1",
        }
    ]


def test_a_sensitive_id_is_left_empty():
    instance = {"attributes": {"id": "x"}, "sensitive_attributes": [[{"value": "id"}]]}
    state = {"resources": [{"type": "t", "name": "n", "instances": [instance]}]}
    assert summary(state).resources[0].id == ""


def test_lock_needs_write_where_the_deployment_lives(acme, deployment, remote):  # noqa: F811
    call, path = acme["call"], f"/deployments/{deployment.id}/lock"
    acme["grant"]("bob", "auditor")
    assert call("bob", "PUT", path).status_code == 403
    assert call("bob", "GET", f"/deployments/{deployment.id}/state").status_code == 200
    assert call("alice", "PUT", path).json() == {
        "deployment_id": str(deployment.id),
        "locked": True,
    }
    assert call("alice", "DELETE", path).json()["locked"] is False
    assert [action for action, _ in remote] == ["lock", "unlock"]


def test_scope_outputs_leave_secrets_out(acme, deployment, remote, sqlite_db):  # noqa: F811
    project = acme["call"]("alice", "POST", "/projects", {"name": "Team"}).json()
    deployment.project_id = uuid.UUID(project["id"])
    sqlite_db.commit()
    rows = acme["call"]("alice", "GET", f"/deployment-outputs?project={project['slug']}").json()
    assert rows == [
        {
            "deployment_id": str(deployment.id),
            "name": "net",
            "stack": "vpc",
            "outputs": {"bucket": "logs"},
        }
    ]


def test_a_stuck_task_is_dropped_by_a_writer(acme, deployment, sqlite_db):  # noqa: F811
    sqlite_db.add_all(
        [
            Tasks(
                workspace_id=deployment.workspace_id,
                project_id=deployment.project_id,
                task_id="stuck",
                deploy_id=deployment.id,
                username="alice",
                squad="team",
                action="Apply",
            ),
            CeleryTaskMeta(task_id="stuck", status="STARTED"),
        ]
    )
    sqlite_db.commit()
    acme["grant"]("bob", "auditor")
    assert acme["call"]("bob", "DELETE", "/tasks/stuck").status_code == 403
    assert acme["call"]("alice", "DELETE", "/tasks/stuck").status_code == 204
    assert sqlite_db.query(CeleryTaskMeta).filter_by(task_id="stuck").count() == 0


def test_scope_outputs_follow_an_environment_scoped_binding(acme, deployment, remote, sqlite_db):  # noqa: F811
    call = acme["call"]
    project = call("alice", "POST", "/projects", {"name": "Team"}).json()
    dev = call("alice", "POST", "/environments", {"name": "dev"}).json()
    prod = call("alice", "POST", "/environments", {"name": "prod"}).json()
    deployment.project_id, deployment.environment_id = (
        uuid.UUID(project["id"]),
        uuid.UUID(prod["id"]),
    )
    sqlite_db.commit()
    acme["grant"]("bob", "developer", project_id=project["id"], environment_id=dev["id"])
    path = f"/deployment-outputs?project={project['slug']}"
    assert call("bob", "GET", path).json() == []  # prod's outputs stay out of reach
    assert call("bob", "GET", f"{path}&environment={prod['id']}").status_code == 403
    assert len(call("alice", "GET", f"{path}&environment={prod['id']}").json()) == 1
