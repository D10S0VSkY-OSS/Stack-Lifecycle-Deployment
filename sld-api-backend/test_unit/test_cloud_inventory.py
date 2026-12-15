# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/cloud-inventory: a read-only listing that runs with the account's credentials."""

import uuid

import pytest

from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.cloud_inventory.domain.resources import RESOURCES, resource_type
from src.cloud_inventory.infrastructure.http import routes
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError
from src.tenancy.infrastructure.models import EnvironmentRow, ProjectRow, WorkspaceRow


class FakeQueue:
    def __init__(self, answer=None):
        self.sent, self.answer = [], answer or {"total": 1, "items": [ROW]}

    def listing(self, payload):
        self.sent.append(payload)
        if self.answer.get("error"):
            raise ValidationFailedError(self.answer["error"], "INVENTORY_REFUSED")
        return self.answer


ROW = {"id": "i-1", "name": "web", "type": "t3.small", "location": "eu-west-1a",
       "state": "running", "tags": {"team": "a"}}  # fmt: skip


def _bind(db, provider="gcp", legacy_id=5):
    workspace = db.query(WorkspaceRow).filter_by(slug="acme").one()
    project = db.query(ProjectRow).filter_by(workspace_id=workspace.id, slug="team").first()
    env = EnvironmentRow(workspace_id=workspace.id, slug=f"e{uuid.uuid4().hex[:5]}", name="dev")
    account = CloudAccountRow(workspace_id=workspace.id, provider=provider,
                              name=f"a{uuid.uuid4().hex[:6]}", mode="credentials", status="ok")  # fmt: skip
    db.add_all([env, account])
    db.flush()
    db.add(CloudAccountBindingRow(workspace_id=workspace.id, account_id=account.id,
                                  provider=provider, project_id=project.id,
                                  environment_id=env.id, legacy_id=legacy_id))  # fmt: skip
    db.commit()


@pytest.fixture
def queue(acme, sqlite_db, monkeypatch):
    acme["call"]("alice", "POST", "/projects", {"name": "Team"})
    _bind(sqlite_db)
    fake = FakeQueue()
    monkeypatch.setattr(routes.CeleryInventoryQueue, "listing", lambda _self, p: fake.listing(p))
    return fake


def test_every_key_maps_to_one_engine_type_of_its_provider():
    for provider, kinds in RESOURCES.items():
        assert all(kind.startswith(f"{provider}.") for kind in kinds.values())
    with pytest.raises(NotFoundError):
        resource_type("gcp", "../../aws.ec2")


def test_a_listing_sends_only_the_engine_type_and_returns_the_rows(acme, queue):
    found = acme["call"]("alice", "GET", "/cloud-inventory/gcp/5/instances")
    assert found.status_code == 200, found.text
    assert found.json()["items"] == [ROW] and found.json()["total"] == 1
    assert set(queue.sent[0]) == {"workspace_id", "provider", "account_id", "resource"}
    assert queue.sent[0]["resource"] == "gcp.instance"


def test_unknown_kind_binding_or_provider_is_refused(acme, queue):
    call = acme["call"]
    assert call("alice", "GET", "/cloud-inventory/gcp/5/nope").status_code == 404
    assert call("alice", "GET", "/cloud-inventory/gcp/99/instances").status_code == 404
    assert call("alice", "GET", "/cloud-inventory/kubernetes/5/instances").status_code == 422
    assert queue.sent == []


def test_a_refusal_from_the_cloud_is_an_error_not_an_empty_list(acme, queue):
    queue.answer = {"error": "permission denied"}
    assert acme["call"]("alice", "GET", "/cloud-inventory/gcp/5/instances").status_code == 422


def test_listing_needs_the_right_to_use_accounts(acme, queue):
    team = next(p for p in acme["call"]("alice", "GET", "/projects").json()["items"])
    role = {"key": "viewer2", "name": "V", "permissions": ["cloud-accounts:read"]}
    assert acme["call"]("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "viewer2", project_id=team["id"])
    assert acme["call"]("bob", "GET", "/cloud-inventory/gcp/5/instances").status_code == 403
    assert queue.sent == []


def test_the_catalog_lists_keys_per_provider(acme):
    found = acme["call"]("alice", "GET", "/cloud-inventory").json()["resources"]
    assert "instances" in found["aws"] and "buckets" in found["gcp"]
