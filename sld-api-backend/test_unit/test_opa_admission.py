# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Admission at job dispatch: denials, fail-closed applies, plans that go on."""

import datetime
import uuid

import pytest
from fastapi import HTTPException

from src.opa_policies.infrastructure import admission_hook
from src.opa_policies.infrastructure.models import OpaPolicyRow
from src.shared.contracts.tasks import DeployParams, TaskName
from src.tenancy.infrastructure.models import WorkspaceRow
from test_unit.test_opa_policies import FakeOpa

FINISHED = datetime.datetime(2030, 1, 1, 10, 0, 0)
WS = uuid.UUID("11111111-1111-1111-1111-111111111111")  # FakeOpa answers for this one


def _params(**extra):
    return DeployParams(
        git_repo="g", name="d", stack_name="s", environment="e", squad="p", branch="main",
        iac_type="terraform", version="1.9", secreto={}, workspace_id=str(WS),
        variables={"region": "ap-south-1", "db_password": "hunter2"}, **extra,
    )  # fmt: skip


@pytest.fixture
def policies(sqlite_db, monkeypatch):
    sqlite_db.add(WorkspaceRow(id=WS, slug="ws", name="WS"))
    sqlite_db.add(OpaPolicyRow(workspace_id=WS, name="regions", rego="deny contains 1 if false"))
    sqlite_db.commit()

    def use(engine):
        monkeypatch.setattr(admission_hook, "_engine", lambda: engine)

    return use


def test_a_denied_deployment_is_refused_with_its_reasons(sqlite_db, policies):
    seen = []

    class Recording(FakeOpa):
        def query(self, path, document):
            if document:
                seen.append(document)
            return super().query(path, document)

    policies(Recording(answer={"deny": ["region ap-south-1 is not allowed"]}))
    with pytest.raises(HTTPException) as refused:
        admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params())
    assert refused.value.status_code == 403 and "ap-south-1" in refused.value.detail
    assert seen[0]["variables"] == {"region": "ap-south-1", "db_password": "***"}


def test_an_allowed_deploy_carries_the_plan_gate_version(sqlite_db, policies):
    policies(FakeOpa())
    admitted = admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params())
    assert admitted.policy_gate


def test_opa_down_refuses_an_apply_but_not_a_plan(sqlite_db, policies):
    policies(FakeOpa(down=True))
    with pytest.raises(HTTPException) as refused:
        admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params())
    assert refused.value.status_code == 503
    assert admission_hook.admitted(sqlite_db, TaskName.PLAN, _params()).policy_gate == ""


def test_destroy_is_never_judged(sqlite_db, policies):
    policies(FakeOpa(down=True))
    assert admission_hook.admitted(sqlite_db, TaskName.DESTROY, _params()).policy_gate == ""


def _deployment(db, task_id="t1"):
    from src.deploy.infrastructure.models import Deploy

    row = Deploy(
        workspace_id=WS, name="d", squad="p", username="u", state_key="key-1", task_id=task_id
    )
    db.add(row)
    db.commit()
    return row


def test_the_last_admission_decision_stays_on_the_deployment(sqlite_db, policies):
    row = _deployment(sqlite_db)
    policies(FakeOpa(answer={"deny": ["region ap-south-1 is not allowed"]}))
    with pytest.raises(HTTPException):
        admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params(state_key="key-1"))
    sqlite_db.rollback()  # the failed request: the record was committed before the 403
    sqlite_db.refresh(row)
    denied = row.policy_decision
    assert denied["decision"] == "denied" and denied["phase"] == "admission"
    assert denied["reasons"] == ["region ap-south-1 is not allowed"] and denied["policy_version"]
    assert denied["decided_at"].endswith("Z")
    policies(FakeOpa())
    admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params(state_key="key-1"))
    sqlite_db.commit()
    sqlite_db.refresh(row)
    assert row.policy_decision["decision"] == "allowed" and row.policy_decision["reasons"] == []


def test_opa_down_at_admission_is_recorded(sqlite_db, policies):
    row = _deployment(sqlite_db)
    policies(FakeOpa(down=True))
    with pytest.raises(HTTPException):
        admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params(state_key="key-1"))
    sqlite_db.rollback()
    sqlite_db.refresh(row)
    assert row.policy_decision["decision"] == "unavailable"


@pytest.mark.parametrize(
    ("message", "decision", "reasons"),
    [
        ("POLICY_DENIED: public bucket; no tags", "denied", ["public bucket", "no tags"]),
        ("POLICY_UNAVAILABLE: the policy engine does not answer", "unavailable", None),
        ("PLAN_TAMPERED: the plan file differs from the judged one", "tampered", None),
        ("PROVIDER_NOT_ALLOWED: x/y is not on the allowlist", "denied", None),
    ],
)
def test_a_plan_gate_refusal_is_recorded_once_per_task(sqlite_db, message, decision, reasons):
    from src.opa_policies.infrastructure.decision_store import record_gate_refusal

    row = _deployment(sqlite_db)
    row.policy_decision = {"decision": "allowed", "policy_version": "abc", "phase": "admission"}
    sqlite_db.commit()
    record_gate_refusal(sqlite_db, "t1", message, finished=FINISHED)
    sqlite_db.refresh(row)
    first = row.policy_decision
    assert first["decision"] == decision and first["phase"] == "plan"
    assert first["policy_version"] == "abc" and first["task_id"] == "t1"
    assert first["reasons"] == (reasons or [message.split(": ", 1)[1]])
    assert first["decided_at"] == "2030-01-01T10:00:00Z"  # when the task ended
    record_gate_refusal(sqlite_db, "t1", message, finished=FINISHED)  # the next poll
    sqlite_db.refresh(row)
    assert row.policy_decision == first


def test_a_later_admission_is_never_overwritten_by_an_older_refusal(sqlite_db, policies):
    from src.opa_policies.infrastructure.decision_store import record_gate_refusal

    row = _deployment(sqlite_db)
    old = datetime.datetime(2000, 1, 1)
    record_gate_refusal(sqlite_db, "t1", "POLICY_DENIED: public", finished=old)
    policies(FakeOpa(answer={"deny": ["region"]}))
    with pytest.raises(HTTPException):
        admission_hook.admitted(sqlite_db, TaskName.DEPLOY, _params(state_key="key-1"))
    record_gate_refusal(sqlite_db, "t1", "POLICY_DENIED: public", finished=old)  # a late poll
    sqlite_db.refresh(row)
    assert row.policy_decision["phase"] == "admission"


def test_a_plan_without_a_verdict_leaves_the_last_decision(sqlite_db, policies):
    row = _deployment(sqlite_db)
    row.policy_decision = {"decision": "denied", "decided_at": "2030-01-01T00:00:00Z"}
    sqlite_db.commit()
    policies(FakeOpa(down=True))
    admission_hook.admitted(sqlite_db, TaskName.PLAN, _params(state_key="key-1"))
    sqlite_db.commit()
    sqlite_db.refresh(row)
    assert row.policy_decision["decision"] == "denied"


def test_the_judged_version_comes_from_the_tasks_own_params(sqlite_db):
    from src.opa_policies.infrastructure.decision_store import gate_version, record_gate_refusal

    assert gate_version([{"policy_gate": "v9"}]) == "v9"
    assert gate_version(None) == "" and gate_version(["x"]) == ""
    row = _deployment(sqlite_db)  # created after admission: no record to read it from
    record_gate_refusal(
        sqlite_db, "t1", "POLICY_DENIED: public", gate_version([{"policy_gate": "v9"}])
    )
    sqlite_db.refresh(row)
    assert row.policy_decision["policy_version"] == "v9"


def test_other_failures_record_nothing(sqlite_db):
    from src.opa_policies.infrastructure.decision_store import record_gate_refusal

    row = _deployment(sqlite_db)
    record_gate_refusal(sqlite_db, "t1", "RuntimeError: job container failed (exit 1)")
    sqlite_db.refresh(row)
    assert row.policy_decision is None


@pytest.mark.parametrize("kind", ["sqlite", "postgres"])
def test_bootstrap_adds_the_decision_column_to_an_older_install_once(kind):
    from sqlalchemy import inspect, text

    from src.opa_policies.infrastructure.decision_store import add_policy_decision_column
    from test_unit.legacy_schema import database

    engine = database(kind)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE deployments (id integer primary key)"))
        add_policy_decision_column(conn)
        add_policy_decision_column(conn)  # a second start changes nothing
        columns = {c["name"] for c in inspect(conn).get_columns("deployments")}
    assert "policy_decision" in columns


def test_a_refused_dispatch_releases_the_deployment_lock(monkeypatch):
    from src.shared.helpers import push_task

    released = []

    def refuse(db, task, params):
        raise HTTPException(status_code=403, detail="POLICY_DENIED: region")

    monkeypatch.setattr(push_task, "stamp", lambda db, params: params)
    monkeypatch.setattr(push_task, "admitted", refuse)
    monkeypatch.setattr(push_task, "release_deploy_lock", lambda db, key: released.append(key))
    with pytest.raises(HTTPException):
        push_task.async_deploy(_params(state_key="key-1"), db=None)
    assert released == ["key-1"]
