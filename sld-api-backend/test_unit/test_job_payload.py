# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Jobs leave stamped with their tenant; locks and state tokens never cross workspaces."""

import uuid

import pytest
from fastapi import HTTPException

from src.deploy.domain import state_token
from src.deploy.infrastructure import job_payload
from src.shared.contracts.tasks import DeployParams
from src.shared.helpers import get_data
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace, current_workspace

KEY = b"k" * 32


def _params(**extra) -> DeployParams:
    base = {"git_repo": "r", "name": "vpc", "stack_name": "custom_net", "environment": "dev"}
    base |= {"squad": "team", "branch": "main", "iac_type": "terraform", "version": "1"}
    base |= {"secreto": {}, "state_key": "ws-a--1"}
    return DeployParams(**base | extra)


def test_the_payload_carries_ids_and_a_token_for_its_own_key(v1_db, monkeypatch):
    monkeypatch.setattr(job_payload.settings, "STATE_TOKEN_KEY", KEY.decode())
    workspace_id = current_workspace(v1_db)
    project = legacy_rows.ensure_project(v1_db.connection(), workspace_id, "team")
    stamped = job_payload.stamp(v1_db, _params())
    assert stamped.workspace_id == str(workspace_id)
    assert stamped.project_id == str(project)
    assert state_token.opens(KEY, stamped.state_token, "ws-a--1")
    assert not state_token.opens(KEY, stamped.state_token, "ws-b--2")


def test_queue_is_the_workspace_one_when_routing_is_on(v1_db, monkeypatch):
    stamped = job_payload.stamp(v1_db, _params())
    assert job_payload.queue_of(v1_db, stamped) == "any"
    monkeypatch.setattr(job_payload.settings, "TASK_ROUTE", True)
    assert job_payload.queue_of(v1_db, stamped) == "ws-v1"


def test_state_tokens_expire_and_cannot_be_forged():
    token = state_token.mint(KEY, "ws-a--1", 60, now=1000)
    assert state_token.opens(KEY, token, "ws-a--1", now=1059)
    assert not state_token.opens(KEY, token, "ws-a--1", now=1061)
    assert not state_token.opens(b"other" * 8, token, "ws-a--1", now=1000)
    head, body, sig = token.split(".")
    assert not state_token.opens(KEY, f"{head}.{body}x.{sig}", "ws-a--1", now=1000)
    assert not state_token.opens(KEY, "plain-shared-token", "ws-a--1", now=1000)


class FakeRedis:
    def __init__(self):
        self.keys = {}

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.keys:
            return None
        self.keys[key] = value
        return True

    def eval(self, script, numkeys, key, token):  # RELEASE_IF_OWNER
        if self.keys.get(key) == token:
            del self.keys[key]


def test_equal_names_in_two_workspaces_take_different_locks(v1_db, monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(get_data, "r", redis)
    get_data.check_deploy_task_pending_state(v1_db, "team-dev-vpc")
    with pytest.raises(HTTPException) as busy:
        get_data.check_deploy_task_pending_state(v1_db, "team-dev-vpc")
    assert busy.value.status_code == 409
    other = WorkspaceRow(id=uuid.uuid4(), slug="other", name="Other")
    v1_db.add(other)
    v1_db.commit()
    bind_workspace(v1_db, other.id)
    get_data.check_deploy_task_pending_state(v1_db, "team-dev-vpc")  # same names, free
    assert len(redis.keys) == 2


def test_only_the_request_that_took_the_lock_releases_it(v1_db, monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(get_data, "r", redis)
    get_data.release_deploy_lock(v1_db, "vpc")  # never took it (drift, import paths)
    redis.keys[get_data.deploy_lock_key(v1_db, "vpc")] = "another request's token"
    get_data.release_deploy_lock(v1_db, "vpc")
    assert list(redis.keys.values()) == ["another request's token"]
    redis.keys.clear()
    get_data.check_deploy_task_pending_state(v1_db, "vpc")
    get_data.release_deploy_lock(v1_db, "vpc")  # the owner
    assert redis.keys == {}


def test_an_expired_lock_retaken_by_another_request_survives_the_first_release(v1_db, monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(get_data, "r", redis)
    get_data.check_deploy_task_pending_state(v1_db, "vpc")
    key = get_data.deploy_lock_key(v1_db, "vpc")
    redis.keys[key] = "the next request's token"  # ours expired, another took it
    get_data.release_deploy_lock(v1_db, "vpc")
    assert redis.keys == {key: "the next request's token"}


def test_coin_travels_only_when_chosen_and_complete_with_its_key_sealed(v1_db, monkeypatch):
    from src.shared.security.vault import decrypt

    coin = {"SLD_COIN_URL": "https://coin.example/", "SLD_COIN_WORKSPACE_ID": "w-1"}
    for key, value in coin.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("SLD_COIN_API_KEY", "agent-key")
    assert job_payload.stamp(v1_db, _params()).cost_estimator == {}
    monkeypatch.setenv("SLD_COST_ESTIMATOR", "coin")
    sent = job_payload.stamp(v1_db, _params()).cost_estimator
    assert sent["url"] == "https://coin.example" and sent["workspace_id"] == "w-1"
    assert sent["api_key"] != "agent-key" and decrypt(sent["api_key"]) == "agent-key"
    monkeypatch.delenv("SLD_COIN_API_KEY")
    assert job_payload.stamp(v1_db, _params()).cost_estimator == {}


def test_the_price_api_travels_only_when_chosen_and_complete(v1_db, monkeypatch):
    from src.shared.security.vault import decrypt

    monkeypatch.setenv("SLD_COST_ESTIMATOR", "price-api")
    monkeypatch.setenv("SLD_PRICE_API_URL", "http://coin-api:8095/")
    assert job_payload.stamp(v1_db, _params()).cost_estimator == {}
    monkeypatch.setenv("SLD_PRICE_API_KEY", "price-key")
    sent = job_payload.stamp(v1_db, _params()).cost_estimator
    assert sent["kind"] == "price-api" and sent["url"] == "http://coin-api:8095"
    assert sent["api_key"] != "price-key" and decrypt(sent["api_key"]) == "price-key"


@pytest.mark.parametrize("name", ["SLD_COIN_API_KEY", "SLD_PRICE_API_KEY"])
def test_the_estimator_keys_are_masked_sealed_settings(name):
    from src.appsettings.infrastructure.repositories import CATALOG

    key = next(item for item in CATALOG if item["key"] == name)
    assert key["secret"] and key["encrypt"]
