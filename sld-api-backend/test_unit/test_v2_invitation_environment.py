# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An invitation to one environment grants that environment only, never its project."""

from src.composition.api_v2 import PREFIX
from test_unit.test_v2_access import _code


def _places(call):
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    other = call("alice", "POST", "/projects", {"name": "Other"}).json()
    dev = call("alice", "POST", "/environments", {"name": "dev", "project": team["id"]}).json()
    far = call("alice", "POST", "/environments", {"name": "dev", "project": other["id"]}).json()
    return team, dev, far


def _invite(call, **scope):
    body = {"email": "dora@example.com", "role": "developer", **scope}
    return call("alice", "POST", "/invitations", body)


def test_accepting_binds_the_environment_only(acme, v2_client, make_user):
    call = acme["call"]
    team, dev, _ = _places(call)
    made = _invite(call, project=team["id"], environment=dev["id"])
    assert made.status_code == 201, made.text
    assert made.json()["invitation"]["environment_id"] == dev["id"]
    _, dora_h = make_user("dora")
    accepted = v2_client.post(f"{PREFIX}/invitations/{made.json()['token']}/accept", headers=dora_h)
    assert accepted.status_code == 200, accepted.text
    members = call("alice", "GET", "/members").json()["items"]
    dora = next(m for m in members if m["username"] == "dora")
    assert [(b["project_id"], b["environment_id"]) for b in dora["bindings"]] == [
        (team["id"], dev["id"])
    ]


def test_the_environment_must_belong_to_the_project_and_the_workspace(acme):
    call = acme["call"]
    team, _, far = _places(call)
    wrong = _invite(call, project=team["id"], environment=far["id"])
    assert _code(wrong) == (422, "SCOPE")
    unknown = _invite(call, project=team["id"], environment="00000000-0000-0000-0000-000000000001")
    assert unknown.status_code == 404
    assert _invite(call, environment=far["id"]).status_code == 422  # a project's, named alone


def test_an_environment_holder_cannot_invite_to_the_whole_project(acme):
    call = acme["call"]
    team, dev, _ = _places(call)
    acme["grant"]("bob", "devops", project_id=team["id"], environment_id=dev["id"])
    whole = call(
        "bob",
        "POST",
        "/invitations",
        {"email": "x@example.com", "role": "viewer", "project": team["id"]},
    )
    assert whole.status_code == 403
