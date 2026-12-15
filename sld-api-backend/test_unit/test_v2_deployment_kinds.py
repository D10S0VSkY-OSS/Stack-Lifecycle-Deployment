# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A deployment's derived cloud and engine, the ?cloud= / ?engine= filters, and the
deployments view: the member's own, else the workspace's, else unified."""

import pytest

from src.deploy.domain.cloud import cloud_of
from src.deploy.infrastructure.models import Deploy
from src.stacks.infrastructure.models import Stack
from src.tenancy.domain.cloud_view import effective_view
from src.tenancy.infrastructure.models import WorkspaceRow

PREFIXES = {"aws": ["aws"], "gcp": ["gcp"], "azure": ["azure"]}
# stack name, icon, engine -> expected cloud
STACKS = [
    ("aws-vpc", None, None, "aws"),
    ("gcp_gke", "kubernetes", "pulumi", "gcp"),  # the prefix (the account) wins
    ("azure-rg", None, "terragrunt", "azure"),
    ("custom_k8s", "helm", "cdk", "kubernetes"),  # custom: the icon decides
    ("lambda", "aws", "cloudformation", "aws"),
    ("site", "cloudflare", "tofu", "other"),
    ("plain", None, None, "other"),
]


@pytest.mark.parametrize(("name", "icon", "_engine", "cloud"), STACKS)
def test_cloud_is_the_prefix_provider_else_the_icon(name, icon, _engine, cloud):
    assert cloud_of(name, icon, PREFIXES) == cloud


def test_precedence_is_mine_then_the_workspace_then_unified():
    assert effective_view("per_provider", "unified") == "per_provider"
    assert effective_view(None, "per_provider") == "per_provider"
    assert effective_view(None, None) == "unified"
    assert effective_view("bogus", "also-bogus") == "unified"


def _seed(db, slug, names):
    workspace = db.query(WorkspaceRow).filter_by(slug=slug).one()
    for name, icon, engine, _ in names:
        db.add(Stack(workspace_id=workspace.id, stack_name=name, icon=icon, iac_type=engine))
        db.add(
            Deploy(
                workspace_id=workspace.id,
                name=f"d-{name}",
                stack_name=name,
                squad="team",
                environment="dev",
                username="alice",
            )
        )
    db.commit()


@pytest.fixture
def seeded(acme, sqlite_db):
    _seed(sqlite_db, "acme", STACKS)
    return acme


def _names(acme, query=""):
    answer = acme["call"]("alice", "GET", f"/deployments{query}")
    assert answer.status_code == 200, answer.text
    return {d["name"]: (d["cloud"], d["engine"]) for d in answer.json()["items"]}


def test_every_deployment_says_its_cloud_and_engine(seeded):
    seen = _names(seeded)
    for name, _icon, engine, cloud in STACKS:
        assert seen[f"d-{name}"] == (cloud, engine or "terraform")


@pytest.mark.parametrize("cloud", ["aws", "gcp", "azure", "kubernetes", "other"])
def test_the_cloud_filter_matches_the_derived_cloud_in_sql(seeded, cloud):
    expected = {f"d-{n}" for n, _i, _e, c in STACKS if c == cloud}
    assert set(_names(seeded, f"?cloud={cloud}")) == expected


def test_the_engine_filter_and_both_together(seeded):
    assert set(_names(seeded, "?engine=terraform")) == {"d-aws-vpc", "d-plain"}
    assert set(_names(seeded, "?engine=pulumi&cloud=gcp")) == {"d-gcp_gke"}
    assert seeded["call"]("alice", "GET", "/deployments?cloud=mars").status_code == 422


def test_filters_never_reach_another_workspace(seeded, v2_client, make_user, sqlite_db):
    _, bob_h = make_user("eve")
    v2_client.post("/api/v2/workspaces", json={"name": "Other"}, headers=bob_h)
    _seed(sqlite_db, "other", [("aws-secret", None, None, "aws")])
    assert "d-aws-secret" not in _names(seeded, "?cloud=aws")
    theirs = v2_client.get("/api/v2/workspaces/other/deployments?cloud=aws", headers=bob_h)
    assert {d["name"] for d in theirs.json()["items"]} == {"d-aws-secret"}
    _, alice_h = seeded["people"]["alice"]
    foreign = v2_client.get("/api/v2/workspaces/other/deployments?cloud=aws", headers=alice_h)
    assert foreign.status_code == 404


def test_the_workspace_default_and_my_override(seeded):
    call = seeded["call"]
    assert call("alice", "GET", "").json()["effective_cloud_view"] == "unified"
    assert call("bob", "PATCH", "/settings", {"cloud_view": "per_provider"}).status_code == 403
    assert call("alice", "PATCH", "/settings", {"cloud_view": "per_provider"}).status_code == 200
    bob = call("bob", "GET", "").json()
    assert (bob["cloud_view"], bob["my_cloud_view"], bob["effective_cloud_view"]) == (
        "per_provider",
        None,
        "per_provider",
    )
    mine = call("bob", "PUT", "/me/preferences", {"cloud_view": "unified"}).json()
    assert mine["effective_cloud_view"] == "unified"
    assert call("alice", "GET", "").json()["effective_cloud_view"] == "per_provider"
    reset = call("bob", "PUT", "/me/preferences", {"cloud_view": None}).json()
    assert reset["my_cloud_view"] is None and reset["effective_cloud_view"] == "per_provider"
