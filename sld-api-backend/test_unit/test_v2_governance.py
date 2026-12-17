# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/governance (cross-tenant cases live in the suite)."""

import uuid

import pytest

from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.policies.infrastructure import policy_runner
from src.tenancy.infrastructure.models import ProjectRow, WorkspaceRow

EBS = {"name": "ebs", "template_key": "aws-orphaned-ebs", "project": "team", "account_id": 7}


def _bind(db, project_slug, legacy_id=7, all_projects=False, provider="aws"):
    """An account bound to a project of acme (or to every one), v1 id legacy_id."""
    workspace = db.query(WorkspaceRow).filter_by(slug="acme").one()
    project = db.query(ProjectRow).filter_by(workspace_id=workspace.id, slug=project_slug).first()
    account = CloudAccountRow(
        workspace_id=workspace.id,
        provider=provider,
        name=f"a{uuid.uuid4().hex[:6]}",
        mode="credentials",
        status="ok",
    )
    db.add(account)
    db.flush()
    binding = CloudAccountBindingRow(
        workspace_id=workspace.id,
        account_id=account.id,
        provider=provider,
        project_id=None if all_projects else project.id,
        all_projects=all_projects,
        legacy_id=legacy_id,
    )
    db.add(binding)
    db.commit()
    return binding


@pytest.fixture
def custodian(monkeypatch, acme, sqlite_db):
    acme["call"]("alice", "POST", "/projects", {"name": "Team"})
    _bind(sqlite_db, "team")
    sent = []
    monkeypatch.setattr(policy_runner, "async_policy_run", lambda **kw: sent.append(kw))
    return sent


def test_policy_lifecycle_and_a_run(acme, custodian):
    call = acme["call"]
    assert call("alice", "GET", "/governance/templates?section=finops").status_code == 200
    created = call("alice", "POST", "/governance/policies", EBS)
    assert created.status_code == 201, created.text
    policy = created.json()
    path = f"/governance/policies/{policy['id']}"
    assert created.headers["location"].endswith(path)
    assert policy["project"] == "team" and policy["last_run"] is None
    queued = call("alice", "POST", f"{path}/runs")
    assert queued.status_code == 202 and custodian[0]["mode"] == "detect"
    runs = call("alice", "GET", f"{path}/runs").json()["items"]
    assert [r["id"] for r in runs] == [queued.json()["run_id"]]
    assert call("alice", "GET", path).json()["last_run"]["status"] == "PENDING"
    assert call("alice", "PATCH", path, {"enabled": False}).json()["enabled"] is False
    assert call("alice", "DELETE", path).status_code == 204
    assert call("alice", "GET", path).status_code == 404


def test_unknown_template_and_no_account(acme, custodian):
    call = acme["call"]
    bad = call("alice", "POST", "/governance/policies", EBS | {"template_key": "nope"})
    assert bad.status_code == 422
    loose = call("alice", "POST", "/governance/policies", EBS | {"account_id": None}).json()
    refused = call("alice", "POST", f"/governance/policies/{loose['id']}/runs")
    assert refused.status_code == 422 and custodian == []


def test_enforce_needs_the_templates_permission(acme, custodian):
    call = acme["call"]
    team = next(p for p in call("alice", "GET", "/projects").json()["items"] if p["slug"] == "team")
    perms = ["governance:read", "governance:write", "governance:run"]
    role = {"key": "gov", "name": "Gov", "permissions": perms}
    assert call("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "gov", project_id=team["id"])
    refused = call("bob", "POST", "/governance/policies", EBS | {"mode": "enforce"})
    assert refused.status_code == 403
    detect = call("bob", "POST", "/governance/policies", EBS).json()
    path = f"/governance/policies/{detect['id']}"
    assert call("bob", "PATCH", path, {"mode": "enforce"}).status_code == 403
    assert call("alice", "PATCH", path, {"mode": "enforce"}).status_code == 200
    assert call("bob", "POST", f"{path}/runs").status_code == 403
    assert custodian == []


def test_another_projects_policy_is_404(acme, custodian):
    call = acme["call"]
    team = next(p for p in call("alice", "GET", "/projects").json()["items"] if p["slug"] == "team")
    call("alice", "POST", "/projects", {"name": "Other"})
    other = call(
        "alice", "POST", "/governance/policies", EBS | {"project": "other", "account_id": None}
    )
    other = other.json()
    acme["grant"]("bob", "devops", project_id=team["id"])
    assert call("bob", "GET", "/governance/policies").json()["items"] == []
    assert call("bob", "POST", f"/governance/policies/{other['id']}/runs").status_code == 404


SSH = EBS | {"name": "ssh", "template_key": "aws-open-ssh-rdp"}


def _gov_role(acme, *extra):
    call = acme["call"]
    team = next(p for p in call("alice", "GET", "/projects").json()["items"] if p["slug"] == "team")
    perms = ["governance:read", "governance:write", "governance:run", *extra]
    role = {"key": "gov", "name": "Gov", "permissions": perms}
    assert call("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "gov", project_id=team["id"])


def test_enforcing_a_security_template_needs_governance_enforce(acme, custodian):
    call = acme["call"]
    _gov_role(acme)
    assert call("bob", "POST", "/governance/policies", SSH | {"mode": "enforce"}).status_code == 403
    acme["grant"]("carol", "devops")  # a system role never holds it
    assert (
        call("carol", "POST", "/governance/policies", SSH | {"mode": "enforce"}).status_code == 403
    )
    owned = call("alice", "POST", "/governance/policies", SSH | {"mode": "enforce"})
    assert owned.status_code == 201
    assert call("bob", "POST", f"/governance/policies/{owned.json()['id']}/runs").status_code == 403


def test_changing_an_enforcing_policy_is_asked_again(acme, custodian):
    call = acme["call"]
    _gov_role(acme)
    enforcing = call("alice", "POST", "/governance/policies", SSH | {"mode": "enforce"}).json()
    path = f"/governance/policies/{enforcing['id']}"
    assert call("bob", "PATCH", path, {"params": {"ports": [1]}}).status_code == 403
    assert call("bob", "PATCH", path, {"region": "eu-west-1"}).status_code == 403
    assert call("bob", "PATCH", path, {"name": "renamed"}).status_code == 200


def test_the_account_must_serve_the_policys_project(acme, custodian, sqlite_db):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Other"})
    _bind(sqlite_db, "other", legacy_id=8)
    assert (
        call("alice", "POST", "/governance/policies", EBS | {"account_id": 99}).status_code == 404
    )
    elsewhere = call("alice", "POST", "/governance/policies", EBS | {"account_id": 8})
    assert elsewhere.status_code == 409
    assert elsewhere.json()["error"]["code"] == "NO_CLOUD_ACCOUNT"
    policy = call("alice", "POST", "/governance/policies", EBS).json()
    sqlite_db.query(CloudAccountBindingRow).filter_by(legacy_id=8).delete()
    binding = sqlite_db.query(CloudAccountBindingRow).filter_by(legacy_id=7).one()
    other = sqlite_db.query(ProjectRow).filter_by(slug="other").one()
    binding.project_id = other.id  # rebound after the policy was saved
    sqlite_db.commit()
    refused = call("alice", "POST", f"/governance/policies/{policy['id']}/runs")
    assert refused.status_code == 409 and custodian == []


@pytest.mark.parametrize(("provider", "template"), [("gcp", "gcp-unattached-disks"),
                                                    ("azure", "azure-unattached-disks")])  # fmt: skip
def test_a_gcp_or_azure_policy_runs_with_its_provider(
    acme, sqlite_db, custodian, provider, template
):
    _bind(sqlite_db, "team", legacy_id=9, provider=provider)
    body = EBS | {"name": provider, "template_key": template, "account_id": 9}
    mismatch = acme["call"]("alice", "POST", "/governance/policies", body)
    assert mismatch.status_code == 422  # the template's provider, not AWS by default
    body["provider"] = provider
    created = acme["call"]("alice", "POST", "/governance/policies", body)
    assert created.status_code == 201, created.text
    queued = acme["call"]("alice", "POST", f"/governance/policies/{created.json()['id']}/runs")
    assert queued.status_code == 202, queued.text
    sent = custodian[-1]
    assert sent["provider"] == provider and sent["mode"] == "detect"
    assert "actions" not in sent["policy"]["policies"][0]  # detect never acts


def test_the_catalog_offers_gcp_and_azure(acme):
    templates = acme["call"]("alice", "GET", "/governance/templates").json()
    providers = {t["provider"] for t in templates}
    assert {"aws", "gcp", "azure"} <= providers


def test_catalog_says_what_enforce_does_and_which_findings_it_fixes(acme):
    items = acme["call"]("alice", "GET", "/governance/templates").json()
    by_key = {t["key"]: t for t in items}
    admin = by_key["gcp-open-admin-ports"]
    # Off, never deleted: a person can turn the rule back on.
    assert admin["fix"] == by_key["gcp-open-firewall"]["fix"] == "disable"
    assert "compute_firewall_ssh_access_from_the_internet_allowed" in admin["scan_checks"]
    assert all((t["fix"] is not None) == t["supports_enforce"] for t in items)
    assert by_key["gcp-public-bucket"]["fix"] is None
