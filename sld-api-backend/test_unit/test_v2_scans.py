# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2 scans, stack variables and git discovery (cross-tenant cases: the suite)."""

import json
import uuid

import pytest

from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.scans.infrastructure import scan_desk
from src.scans.infrastructure.models import ScanResult
from src.stacks.infrastructure.models import Stack
from src.tenancy.infrastructure.models import WorkspaceRow


@pytest.fixture
def workspace(acme, sqlite_db):
    return sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()


@pytest.fixture
def queue(monkeypatch):
    sent = []
    monkeypatch.setattr(
        scan_desk, "async_iac_scan", lambda **kw: sent.append(("iac", kw["scanner"]))
    )
    monkeypatch.setattr(scan_desk, "async_account_scan", lambda **kw: sent.append(("cloud",)))
    return sent


@pytest.fixture
def stack(workspace, sqlite_db):
    row = Stack(
        workspace_id=workspace.id,
        stack_name="db",
        git_repo="https://git/x",
        var_json={
            "variable": {
                "password": {"type": "string", "default": "hunter2", "sensitive": True},
                "size": {"type": "number", "default": 1},
            }
        },
    )
    sqlite_db.add(row)
    sqlite_db.commit()
    return row


def _key():
    return {"Idempotency-Key": uuid.uuid4().hex}


def test_variables_mask_sensitive_defaults(acme, stack):
    out = acme["call"]("alice", "GET", f"/stacks/{stack.id}/variables")
    assert out.status_code == 200 and "hunter2" not in out.text and "size" in out.text


def test_an_iac_scan_is_queued_once_and_read_back(acme, stack, queue):
    call, headers = acme["call"], acme["people"]["alice"][1] | _key()
    first = call("alice", "POST", f"/stacks/{stack.id}/scans", {"scanner": "trivy"}, headers)
    again = call("alice", "POST", f"/stacks/{stack.id}/scans", {"scanner": "trivy"}, headers)
    assert first.status_code == 202, first.text
    assert again.json()["id"] == first.json()["id"] and queue == [("iac", "trivy")]
    assert call("alice", "GET", "/scans").json()["items"][0]["target"] == "db"
    assert call("alice", "GET", "/activity").json()["items"][0]["action"] == "IaC scan of stack db"
    scan_id = first.json()["id"]
    acme["grant"]("bob", "auditor")
    assert call("bob", "GET", f"/scans/{scan_id}").status_code == 200
    assert call("bob", "DELETE", f"/scans/{scan_id}").status_code == 403
    assert call("alice", "DELETE", f"/scans/{scan_id}").status_code == 204


def test_a_scan_needs_a_key_and_scans_run(acme, stack, queue):
    assert acme["call"]("alice", "POST", f"/stacks/{stack.id}/scans", {}).status_code == 422
    acme["grant"]("bob", "auditor")
    headers = acme["people"]["bob"][1] | _key()
    assert acme["call"]("bob", "POST", f"/stacks/{stack.id}/scans", {}, headers).status_code == 403
    assert queue == []


def test_another_workspaces_binding_is_never_scanned(acme, sqlite_db, queue):
    other = WorkspaceRow(id=uuid.uuid4(), slug="other", name="Other")
    account = CloudAccountRow(
        workspace_id=other.id, provider="aws", name="o", mode="credentials", status="ok"
    )
    sqlite_db.add_all([other, account])
    sqlite_db.flush()
    sqlite_db.add(
        CloudAccountBindingRow(
            workspace_id=other.id,
            account_id=account.id,
            provider="aws",
            all_projects=True,
            environment_id=uuid.uuid4(),
            legacy_id=41,
        )
    )
    sqlite_db.commit()
    body = {"provider": "aws", "binding_id": 41}
    headers = acme["people"]["alice"][1] | _key()
    assert acme["call"]("alice", "POST", "/scans", body, headers).status_code == 404
    assert queue == [] and sqlite_db.query(ScanResult).count() == 0


def test_an_iac_scan_needs_scans_run_on_every_project_of_the_stack(acme, stack, queue, sqlite_db):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    ops = call("alice", "POST", "/projects", {"name": "Ops"}).json()
    stack.project_ids = [team["id"], ops["id"]]
    sqlite_db.commit()
    acme["grant"]("bob", "devops", project_id=team["id"])  # scans:run in Team only
    headers = acme["people"]["bob"][1] | _key()
    assert call("bob", "POST", f"/stacks/{stack.id}/scans", {}, headers).status_code == 403
    acme["grant"]("bob", "devops", project_id=ops["id"])
    headers = acme["people"]["bob"][1] | _key()
    assert call("bob", "POST", f"/stacks/{stack.id}/scans", {}, headers).status_code == 202


def test_a_large_scan_reads_back_by_severity_and_without_the_prose():
    from src.scans.application.dto import narrow_summary

    summary = json.dumps({"shown": 3, "total_fail": 3, "findings": [
        {"severity": "critical", "check": "rdp", "risk": "long", "remediation": "long"},
        {"severity": "high", "check": "editor", "risk": "long", "remediation": "long"},
        {"severity": "medium", "check": "logs", "risk": "long", "remediation": "long"},
    ]})  # fmt: skip
    narrowed = json.loads(narrow_summary(summary, "Critical, high", brief=True))
    assert narrowed["findings"] == [
        {"severity": "critical", "check": "rdp"},
        {"severity": "high", "check": "editor"},
    ]
    assert narrowed["shown"] == 2 and narrowed["total_fail"] == 3
    assert narrow_summary(summary, None, False) == summary
    assert narrow_summary("not json", "high", True) == "not json"


def test_a_brief_list_keeps_the_counts_and_drops_the_findings():
    from src.scans.application.dto import counts_only

    full = json.dumps({"severity": {"high": 2}, "findings": [{"check": "a"}], "error": None})
    assert json.loads(counts_only(full)) == {"severity": {"high": 2}, "error": None}
    assert counts_only(None) is None
    assert counts_only("not json") == "not json"
