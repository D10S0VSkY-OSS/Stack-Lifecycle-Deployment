# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/deployment-regions: the overview's world map (cross-tenant
cases live in the suite)."""

import uuid

from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.dashboards.application.regions import Placed, by_region, located, region_of
from src.dashboards.infrastructure.sql_region_sources import stack_default
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.models import WorkspaceRow


def test_region_of_reads_only_a_region_like_variable():
    assert region_of({"region": "us-east-1", "password": "x"}) == "us-east-1"
    assert region_of({"location": "West Europe"}) == "westeurope"
    assert region_of({"aws_region": "EU-WEST-1"}) == "eu-west-1"
    assert region_of({"region": "https://evil.example/x"}) == "unknown"
    assert region_of({"region": 3}) == "unknown"
    assert region_of(None) == "unknown"


def test_by_region_counts_all_and_names_a_capped_few():
    placed = [Placed(i, f"d{i}", "dev", "aws", "us-east-1") for i in range(25)]
    placed.append(Placed(99, "g", None, "gcp", "europe-west1"))
    out = by_region(placed).items
    assert [(r.region, r.provider, r.deployments) for r in out] == [
        ("us-east-1", "aws", 25),
        ("europe-west1", "gcp", 1),
    ]
    assert len(out[0].items) == 20


def _deploy(db, workspace, project, environment, name, region):
    db.add(
        Deploy(
            workspace_id=workspace.id,
            project_id=uuid.UUID(project["id"]),
            environment_id=uuid.UUID(environment["id"]),
            name=name,
            stack_name="aws_bucket",
            squad=project["slug"],
            environment=environment["name"],
            username="alice",
            variables={"region": region, "secret": "never-out"},
        )
    )


def test_readers_see_the_regions_of_their_own_bindings_only(acme, sqlite_db):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    other = call("alice", "POST", "/projects", {"name": "Other"}).json()
    envs = {
        name: call("alice", "POST", "/environments", {"name": name, "project": team["id"]}).json()
        for name in ("dev", "pro")
    }
    far = call("alice", "POST", "/environments", {"name": "dev", "project": other["id"]}).json()
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    _deploy(sqlite_db, workspace, team, envs["dev"], "a", "us-east-1")
    _deploy(sqlite_db, workspace, team, envs["pro"], "b", "eu-west-1")
    _deploy(sqlite_db, workspace, other, far, "c", "ap-south-1")
    sqlite_db.commit()
    everything = call("alice", "GET", "/deployment-regions")
    assert everything.status_code == 200, everything.text
    assert "never-out" not in everything.text
    regions = {r["region"]: r for r in everything.json()["items"]}
    assert set(regions) == {"us-east-1", "eu-west-1", "ap-south-1"}
    assert regions["us-east-1"]["provider"] == "aws"
    acme["grant"]("bob", "auditor", project_id=team["id"])
    seen = call("bob", "GET", "/deployment-regions").json()["items"]
    assert sorted(r["region"] for r in seen) == ["eu-west-1", "us-east-1"]
    # An environment binding reaches that environment's deployments only.
    acme["grant"]("carol", "auditor", project_id=team["id"], environment_id=envs["dev"]["id"])
    seen = call("carol", "GET", "/deployment-regions").json()["items"]
    assert [(r["region"], [i["name"] for i in r["items"]]) for r in seen] == [("us-east-1", ["a"])]


def test_located_falls_back_in_order_and_only_to_region_codes():
    assert located({"region": "eu-west-1"}, "us-east-1", "ap-south-1") == "eu-west-1"
    assert located({}, None, "ap-south-1") == "ap-south-1"
    assert located(None, "us-east-2", "ap-south-1") == "us-east-2"
    assert located({}, "https://x", None) == "unknown"


def test_stack_default_reads_the_region_variable_default():
    assert stack_default({"variable": {"region": {"default": "us-east-1"}}}) == "us-east-1"
    assert stack_default({"variable": {"region": {"type": "string"}}}) is None
    assert stack_default(None) is None


def test_a_deployment_without_region_takes_its_account_then_its_stack(acme, sqlite_db):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    envs = {
        name: call("alice", "POST", "/environments", {"name": name, "project": team["id"]}).json()
        for name in ("dev", "pro")
    }
    workspace = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    account = CloudAccountRow(
        workspace_id=workspace.id,
        provider="aws",
        name="a",
        mode="keys",
        region="eu-north-1",
        status="ok",
        settings={},
    )
    sqlite_db.add(account)
    sqlite_db.flush()
    sqlite_db.add(
        CloudAccountBindingRow(
            workspace_id=workspace.id,
            account_id=account.id,
            provider="aws",
            project_id=uuid.UUID(team["id"]),
            environment_id=uuid.UUID(envs["dev"]["id"]),
            legacy_id=1,
        )
    )
    sqlite_db.add(
        Stack(
            workspace_id=workspace.id,
            stack_name="aws_bucket",
            var_json={"variable": {"region": {"default": "sa-east-1"}}},
        )
    )
    for env in ("dev", "pro"):
        _deploy(sqlite_db, workspace, team, envs[env], env, None)
    sqlite_db.commit()
    seen = call("alice", "GET", "/deployment-regions").json()["items"]
    assert {r["region"]: [i["name"] for i in r["items"]] for r in seen} == {
        "eu-north-1": ["dev"],
        "sa-east-1": ["pro"],
    }
