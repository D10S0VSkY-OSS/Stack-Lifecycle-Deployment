# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/imports: brownfield adoption once per Idempotency-Key."""

import pytest

from src.deploy.infrastructure.http import imports
from test_unit.test_v2_deployments import deployment  # noqa: F401  (fixture)

BLOCKS = [{"address": "aws_s3_bucket.logs", "id": "acme-logs"}]


@pytest.fixture
def importer(monkeypatch):
    calls = []

    async def launch(db, deploy, squad, user, source):
        calls.append((deploy.name, squad, deploy.import_blocks, user.username))
        return {"task": f"import-{len(calls)}", "deploy_id": 40 + len(calls)}

    monkeypatch.setattr(imports, "launch_import", launch)
    return calls


def _body(acme, **extra):
    acme["call"]("alice", "POST", "/projects", {"name": "Team"})
    env = acme["call"]("alice", "POST", "/environments", {"name": "dev"}).json()
    return {
        "name": "logs",
        "stack": "vpc",
        "project": "team",
        "environment": env["id"],
        "import_blocks": BLOCKS,
        **extra,
    }


def _post(acme, who, body, key):
    headers = acme["people"][who][1] | ({"Idempotency-Key": key} if key else {})
    return acme["call"](who, "POST", "/imports", body, headers)


def test_an_import_is_queued_once_per_key(acme, deployment, importer):  # noqa: F811
    body = _body(acme)
    first = _post(acme, "alice", body, "import-key-1")
    assert first.status_code == 202, first.text
    assert first.json() == {
        "deployment_id": "41",
        "action": "import",
        "task_id": "import-1",
        "status": "queued",
    }
    assert first.headers["location"].endswith("/tasks/import-1")
    again = _post(acme, "alice", body, "import-key-1")
    assert again.json() == first.json() and len(importer) == 1
    other = _post(acme, "alice", body | {"name": "other"}, "import-key-1")
    assert other.status_code == 422
    assert _post(acme, "alice", body, None).status_code == 422
    assert importer == [("logs", "team", BLOCKS, "alice")]


def test_an_import_needs_plan_where_it_lands(acme, deployment, importer):  # noqa: F811
    body = _body(acme)
    acme["grant"]("bob", "auditor")
    assert _post(acme, "bob", body, "import-key-2").status_code == 403
    assert _post(acme, "alice", body | {"import_blocks": []}, "import-key-3").status_code == 422
    assert importer == []
