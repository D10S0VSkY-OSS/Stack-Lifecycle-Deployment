# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/stacks behaviour (cross-tenant cases live in the suite)."""

import pytest

from src.stacks.infrastructure.http import routes
from src.stacks.infrastructure.registration import store

VARIABLES = ("task-1", {"variable": {"region": {}}}, ["region"])


@pytest.fixture
def git(monkeypatch):
    """Registering reads variables.tf from a fixed answer instead of a worker clone."""
    monkeypatch.setattr(
        routes, "register", lambda db, stack, user, sid: store(db, stack, user, VARIABLES, sid)
    )


def _stack(**extra):
    return {"name": "aws_vpc", "git_repo": "https://git.example.com/vpc.git", **extra}


def test_stack_crud_with_location_and_204(acme, git):
    call = acme["call"]
    created = call("alice", "POST", "/stacks", _stack())
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith(f"/stacks/{body['id']}")
    assert body["variables"] == ["region"] and body["project_ids"] == []
    assert body["engine_options"] == {}
    assert call("alice", "POST", "/stacks", _stack()).status_code == 409
    listed = call("alice", "GET", "/stacks").json()
    assert [s["name"] for s in listed["items"]] == ["aws_vpc"]
    changed = call("alice", "PATCH", f"/stacks/{body['id']}", {"description": "net"})
    assert changed.status_code == 200 and changed.json()["description"] == "net"
    assert call("alice", "GET", f"/stacks/{body['id']}/form").status_code == 200
    assert call("alice", "DELETE", f"/stacks/{body['id']}").status_code == 204
    assert call("alice", "GET", f"/stacks/{body['id']}").status_code == 404
    actions = [e["action"] for e in call("alice", "GET", "/activity").json()["items"]]
    assert {"Create Stack aws_vpc", "Update Stack aws_vpc", "Delete Stack aws_vpc"} <= set(actions)


def test_a_project_stack_is_seen_and_changed_only_in_that_project(acme, git):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    other = call("alice", "POST", "/projects", {"name": "Other"}).json()
    stack = call("alice", "POST", "/stacks", _stack(projects=["other"])).json()
    assert stack["project_ids"] == [other["id"]]
    acme["grant"]("bob", "devops", project_id=team["id"])
    assert call("bob", "GET", "/stacks").json()["items"] == []
    assert call("bob", "GET", f"/stacks/{stack['id']}").status_code == 404
    refused = call("bob", "POST", "/stacks", _stack(name="aws_db", projects=["other"]))
    assert refused.status_code == 403
    mine = call("bob", "POST", "/stacks", _stack(name="aws_db", projects=["team"]))
    assert mine.status_code == 201, mine.text
    assert call("bob", "POST", "/stacks", _stack(name="aws_all")).status_code == 403


def test_only_an_approver_lifts_the_approval_gate(acme, git):
    call = acme["call"]
    stack = call("alice", "POST", "/stacks", _stack(requires_admin_approval=True)).json()
    acme["grant"]("bob", "devops")
    lift = {"requires_admin_approval": False}
    assert call("bob", "PATCH", f"/stacks/{stack['id']}", lift).status_code == 403
    assert call("alice", "PATCH", f"/stacks/{stack['id']}", lift).status_code == 200


def test_an_icon_from_the_allowlist_is_kept_and_anything_else_is_422(acme, git):
    call = acme["call"]
    created = call("alice", "POST", "/stacks", _stack(icon="aws")).json()
    assert created["icon"] == "aws"
    one = f"/stacks/{created['id']}"
    assert call("alice", "PATCH", one, {"description": "net"}).json()["icon"] == "aws"
    assert call("alice", "PATCH", one, {"icon": "database"}).json()["icon"] == "database"
    for bad in ("/etc/passwd", "https://evil/x.svg", "AWS", ""):
        refused = call("alice", "PATCH", one, {"icon": bad})
        assert refused.status_code == 422, bad
    assert call("alice", "POST", "/stacks", _stack(name="aws_x", icon="nope")).status_code == 422
    assert call("alice", "GET", one).json()["icon"] == "database"
    plain = call("alice", "POST", "/stacks", _stack(name="aws_plain"))
    assert plain.status_code == 201, plain.text
    assert plain.json()["icon"] is None


def test_a_gallery_image_is_kept_and_any_other_path_is_422(acme, git):
    call = acme["call"]
    image = "/static/assets/img/gallery/AWS/Management & Governance/AWS-CloudFormation.svg"
    created = call("alice", "POST", "/stacks", _stack(icon_path=image))
    assert created.status_code == 201, created.text
    one = f"/stacks/{created.json()['id']}"
    for bad in (
        "https://evil/x.svg",
        "/static/assets/img/gallery/../../x.svg",
        "aws.svg",
        "/static/assets/img/gallery/AWS/x.png",
        "//evil/static/assets/img/gallery/AWS/x.svg",
        "javascript:alert(1)",
    ):
        assert call("alice", "PATCH", one, {"icon_path": bad}).status_code == 422, bad
    assert call("alice", "PATCH", one, {"icon_path": ""}).json()["icon_path"] == ""


def test_v1_checks_the_icon_on_input_and_still_reads_any_stored_row():
    from pydantic import ValidationError

    from src.stacks.domain.stacks import StackBase, StackCreate

    base = {"stack_name": "s", "git_repo": "https://h/r.git", "description": ""}
    assert StackCreate(**base, icon="gcp").icon == "gcp"
    with pytest.raises(ValidationError):
        StackCreate(**base, icon="../x")
    assert StackBase(**base, icon="legacy-anything").icon == "legacy-anything"
