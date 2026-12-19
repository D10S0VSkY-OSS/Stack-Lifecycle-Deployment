# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2 takes sld-mcp's calls: workspace credential AND user delegation, pinned to
the credential's workspace, on a closed list of reads, with the user's own scope."""

import uuid

import pytest

from src.assistant.infrastructure import workspace_credentials as wc
from src.assistant.infrastructure.delegation import mint
from src.composition.api_v2 import PREFIX
from src.deploy.infrastructure.models import Deploy

KEY = b"delegation-key-for-tests-0123456789"
KPI = {"spec": {"type": "kpi", "title": "k", "query": {"metric": "deployments"}}}


@pytest.fixture
def world(acme, sqlite_db, v2_client, monkeypatch):
    monkeypatch.setenv("SLD_MCP_DELEGATION_KEY", KEY.decode())
    call = acme["call"]
    ws = uuid.UUID(call("alice", "GET", "").json()["id"])
    project = call("alice", "POST", "/projects", {"name": "Team"}).json()["id"]
    envs = {
        name: call("alice", "POST", "/environments", {"name": name, "project": project}).json()
        for name in ("dev", "pro")
    }
    for name, env in envs.items():
        sqlite_db.add(
            Deploy(
                workspace_id=ws,
                project_id=uuid.UUID(project),
                environment_id=uuid.UUID(env["id"]),
                name=f"app-{name}",
                stack_name="s",
                squad="team",
                environment=name,
                username="alice",
            )
        )
    sqlite_db.commit()
    acme["grant"]("carol", "developer", project_id=project, environment_id=envs["dev"]["id"])
    credential = wc.bearer(sqlite_db.connection(), ws)
    people = {who: acme["people"][who][0] for who in ("alice", "carol")}

    def as_(who, method, path, body=None, workspace=ws, headers=None):
        delegation = mint(KEY, people[who].id, ws, None)
        sent = {"Authorization": f"Bearer {credential}", "X-SLD-User": delegation}
        url = f"{PREFIX}/workspaces/{workspace}{path}"
        return v2_client.request(method, url, json=body, headers=headers or sent)

    return {"as": as_, "ws": ws, "credential": credential, "people": people,
            "project": project, "envs": envs}  # fmt: skip


def test_a_delegated_read_sees_the_users_own_scope(world):
    names = {
        who: {d["name"] for d in world["as"](who, "GET", "/deployments").json()["items"]}
        for who in ("alice", "carol")
    }
    assert names == {"alice": {"app-dev", "app-pro"}, "carol": {"app-dev"}}
    kpi = world["as"]("carol", "POST", "/dashboards/chart-data", KPI)
    assert kpi.status_code == 200 and kpi.json()["rows"] == [["total", 1.0]]


def test_only_listed_reads_are_reached(world):
    assert world["as"]("alice", "GET", "/members").status_code == 403
    assert world["as"]("alice", "POST", "/projects", {"name": "x"}).status_code == 403
    # The assistant may compose a stack; saving it, planning and applying stay the person's.
    assert world["as"]("alice", "GET", "/module-catalog").status_code == 200
    preview = world["as"]("alice", "POST", "/stack-compositions/previews", {})
    assert preview.status_code == 422  # reached, and refused only for what it says
    for method, path in (
        ("POST", "/stack-compositions"),
        ("PUT", "/stack-monorepo"),
        ("POST", "/stacks"),
        ("POST", "/deployments"),
        ("POST", "/deployments/1/plans"),
        ("POST", "/deployments/1/applies"),
        ("POST", "/deployments/1/approvals"),
        ("POST", "/deployments/1/destroys"),
        ("DELETE", "/deployments/1"),
    ):
        assert world["as"]("alice", method, path, {}).status_code == 403, path
    assert world["as"]("alice", "DELETE", "/deployments/1").status_code == 403


def test_either_half_alone_or_a_forged_one_is_refused(world):
    ws, credential = world["ws"], world["credential"]
    alice = world["people"]["alice"].id
    for headers in (
        {"Authorization": f"Bearer {credential}"},
        {"Authorization": f"Bearer {credential}", "X-SLD-User": mint(b"forged", alice, ws, None)},
        {
            "Authorization": f"Bearer {credential}",
            "X-SLD-User": mint(KEY, alice, uuid.uuid4(), None),
        },
        {"Authorization": "Bearer sldak_nope.nope", "X-SLD-User": mint(KEY, alice, ws, None)},
        {"X-SLD-User": mint(KEY, alice, ws, None)},
    ):
        assert world["as"]("alice", "GET", "/deployments", headers=headers).status_code == 401


def test_the_credential_is_pinned_to_its_own_workspace(world, acme, v2_client):
    alice_headers = acme["people"]["alice"][1]
    v2_client.post(f"{PREFIX}/workspaces", json={"name": "Beta"}, headers=alice_headers)
    assert world["as"]("alice", "GET", "/deployments", workspace="beta").status_code == 404


def test_a_personal_mcp_token_reads_for_its_own_holder_only(world, sqlite_db):
    from src.assistant.infrastructure import mcp_tokens

    ws, alice, carol = world["ws"], world["people"]["alice"], world["people"]["carol"]
    _, token = mcp_tokens.issue(sqlite_db.connection(), ws, alice.id, "ide")
    sqlite_db.commit()

    def sent(user):
        return {"Authorization": f"Bearer {token}", "X-SLD-User": mint(KEY, user.id, ws, None)}

    assert world["as"]("alice", "GET", "/deployments", headers=sent(alice)).status_code == 200
    assert world["as"]("alice", "GET", "/deployments", headers=sent(carol)).status_code == 401


def test_the_kiboop_sees_only_the_cloud_accounts_of_the_askers_scope(
    world, acme, sqlite_db, v2_client
):
    from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow

    ws, project = world["ws"], uuid.UUID(world["project"])
    for legacy_id, env in enumerate(("dev", "pro"), start=21):
        account = CloudAccountRow(workspace_id=ws, provider="gcp", name=f"gcp-{env}",
                                  mode="credentials", status="ok")  # fmt: skip
        sqlite_db.add(account)
        sqlite_db.flush()
        sqlite_db.add(CloudAccountBindingRow(
            workspace_id=ws, account_id=account.id, provider="gcp", project_id=project,
            environment_id=uuid.UUID(world["envs"][env]["id"]), legacy_id=legacy_id))  # fmt: skip
    sqlite_db.commit()
    seen = {
        who: [a["name"] for a in world["as"](who, "GET", "/cloud-accounts").json()["items"]]
        for who in ("alice", "carol")
    }
    assert seen == {"alice": ["gcp-dev", "gcp-pro"], "carol": ["gcp-dev"]}
    # The pass of this workspace never reads another one, even one its holder owns.
    alice_headers = acme["people"]["alice"][1]
    v2_client.post(f"{PREFIX}/workspaces", json={"name": "Beta"}, headers=alice_headers)
    assert world["as"]("alice", "GET", "/cloud-accounts", workspace="beta").status_code == 404
