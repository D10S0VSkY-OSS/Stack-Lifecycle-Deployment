# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Scoped-access suite, parametrised from the OpenAPI: a binding narrower than the
workspace sees its own scope only, in lists, counts and direct reads.

Workspace acme has projects `inside` and `outside` and environments `dev` and `pro`.
bob is a viewer of `inside` (whole project); carol a developer of `inside` / `dev` only.
Every v2 GET without a path parameter of its own is called as each of them, and no
answer may name a row of a place they do not reach.
"""

import uuid

import pytest
from sqlalchemy import select

from src.budgets.infrastructure.models import Budget
from src.composition.api_v2 import PREFIX
from src.deploy.infrastructure.models import Deploy
from src.policies.infrastructure.models import Policy
from src.scans.infrastructure.models import ScanResult
from src.scheduler.infrastructure.models import Schedule
from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks
from src.tenancy.infrastructure.models import ProjectRow
from src.workflows.infrastructure.models import Workflow, WorkflowRun

OUTSIDE = "outside-zz"  # the project nobody here reaches: its slug must never show


def _place(call, kind, name):
    response = call("alice", "POST", f"/{kind}", {"name": name})
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["id"])


def _deployment(db, ws, project, environment, name):
    row = Deploy(
        workspace_id=ws,
        project_id=project,
        environment_id=environment,
        name=name,
        stack_name="s",
        squad=name,
        environment=name,
        username="alice",
        user_id=1,
        task_id=f"task-{name}",
    )
    db.add(row)
    db.flush()
    db.add(
        Tasks(
            workspace_id=ws,
            project_id=project,
            task_id=f"task-{name}",
            task_name=name,
            deploy_id=row.id,
            username="alice",
            squad=name,
            action="Apply",
        )
    )
    db.add(CeleryTaskMeta(task_id=f"task-{name}", status="SUCCESS"))
    db.add(
        ScanResult(
            workspace_id=ws,
            project_id=project,
            environment_id=environment,
            provider="iac",
            scanner="checkov",
            squad=name,
            environment=name,
            target=name,
        )
    )
    return row


def _project_rows(db, ws, project, name):
    """Rows with a project and no environment: only whole-project bindings reach them."""
    policy = Policy(workspace_id=ws, project_id=project, name=name, template_key="t", squad=name)
    flow = Workflow(
        workspace_id=ws, project_id=project, name=name, squad=name, definition={"environments": {}}
    )
    db.add_all(
        [
            policy,
            flow,
            Budget(workspace_id=ws, project_id=project, squad=name, amount=1, notes=name),
        ]
    )
    db.flush()
    db.add(
        WorkflowRun(
            workspace_id=ws,
            project_id=project,
            workflow_id=flow.id,
            squad=name,
            status="RUNNING",
            username=name,
        )
    )
    db.add(
        Schedule(
            workspace_id=ws,
            project_id=project,
            target_kind="policy",
            target_id=policy.id,
            squad=name,
            action="custodian",
            cron="0 3 * * *",
            created_by=1,
        )
    )


@pytest.fixture
def scoped(acme, sqlite_db):
    call = acme["call"]
    inside, outside = (_place(call, "projects", n) for n in ("inside-zz", OUTSIDE))
    dev, pro = (_place(call, "environments", n) for n in ("dev-zz", "pro-zz"))
    ws = sqlite_db.scalar(select(ProjectRow.workspace_id).where(ProjectRow.id == inside))
    mine = _deployment(sqlite_db, ws, inside, dev, "inside-dev")
    others = [
        _deployment(sqlite_db, ws, inside, pro, "inside-pro"),
        _deployment(sqlite_db, ws, outside, dev, "outside-dev"),
    ]
    _project_rows(sqlite_db, ws, inside, "inside-whole")
    _project_rows(sqlite_db, ws, outside, "outside-whole")
    sqlite_db.commit()
    acme["grant"]("bob", "viewer", project_id=str(inside))
    acme["grant"]("carol", "developer", project_id=str(inside), environment_id=str(dev))
    return {"call": call, "mine": mine.id, "others": [o.id for o in others]}


def _list_operations(client):
    spec = client.get(f"{PREFIX}/openapi.json").json()
    found = []
    for path, ops in spec["paths"].items():
        tail = path.removeprefix("/workspaces/{ws}")
        if "get" in ops and tail != path and "{" not in tail:
            found.append(tail)
    return sorted(found)


# What each caller must never read: bob a whole project away, carol also the other
# environment of hers and the rows of her project that have no environment.
FORBIDDEN = {
    "bob": (OUTSIDE, "outside-dev", "outside-whole"),
    "carol": (OUTSIDE, "outside-dev", "outside-whole", "inside-pro", "inside-whole"),
}


@pytest.mark.parametrize("who", sorted(FORBIDDEN))
def test_no_list_names_a_row_out_of_scope(scoped, v2_client, who):
    walked = _list_operations(v2_client)
    assert "/deployments" in walked and "/tasks" in walked  # the walk reaches the lists
    for path in walked:
        body = scoped["call"](who, "GET", path).text
        leaked = [word for word in FORBIDDEN[who] if word in body]
        assert not leaked, f"GET {path} as {who} names {leaked}"


def test_each_sees_their_own_scope(scoped):
    call = scoped["call"]
    names = {
        who: {d["name"] for d in call(who, "GET", "/deployments").json()["items"]}
        for who in FORBIDDEN
    }
    assert names == {"bob": {"inside-dev", "inside-pro"}, "carol": {"inside-dev"}}
    assert [p["slug"] for p in call("carol", "GET", "/projects").json()["items"]] == ["inside-zz"]
    tasks = call("carol", "GET", "/tasks").json()["items"]
    assert [t["name"] for t in tasks] == ["inside-dev"]


@pytest.mark.parametrize("who", sorted(FORBIDDEN))
def test_out_of_scope_ids_answer_404(scoped, who):
    call = scoped["call"]
    hidden = scoped["others"] if who == "carol" else scoped["others"][1:]
    for deployment in hidden:
        for tail in ("", "/variables", "/outputs", "/power-plan"):
            status = call(who, "GET", f"/deployments/{deployment}{tail}").status_code
            assert status == 404, (who, deployment, tail)


def test_writes_follow_the_environment(scoped):
    call, body = scoped["call"], {"protected": True}
    mine, pro = scoped["mine"], scoped["others"][0]
    assert call("carol", "PUT", f"/deployments/{mine}/protection", body).status_code == 200
    assert call("carol", "PUT", f"/deployments/{pro}/protection", body).status_code == 404
    assert call("bob", "PUT", f"/deployments/{mine}/protection", body).status_code == 403


def _chart(call, who, metric, dimension="squad"):
    spec = {"type": "table", "title": "t", "query": {"metric": metric, "dimension": dimension}}
    response = call(who, "POST", "/dashboards/chart-data", {"spec": spec})
    assert response.status_code == 200, response.text
    return {row[0] for row in response.json()["rows"]}


@pytest.mark.parametrize("metric", ["deployments", "runs", "cost"])
def test_chart_data_follows_the_places_reached(scoped, metric):
    call = scoped["call"]
    seen = {who: _chart(call, who, metric) for who in FORBIDDEN}
    if metric == "cost":  # no row of the fixture is priced: nothing, never another place
        assert seen == {"bob": set(), "carol": set()}
        return
    assert seen == {"bob": {"inside-dev", "inside-pro"}, "carol": {"inside-dev"}}


def test_overview_kpi_counts_the_environment_of_an_environment_binding(scoped):
    spec = {"type": "kpi", "title": "k", "query": {"metric": "deployments"}}
    body = scoped["call"]("carol", "POST", "/dashboards/chart-data", {"spec": spec}).json()
    assert body["rows"] == [["total", 1.0]]


def test_the_map_counts_the_places_reached(scoped):
    for who, names in {"bob": {"inside-dev", "inside-pro"}, "carol": {"inside-dev"}}.items():
        regions = scoped["call"](who, "GET", "/deployment-regions").json()["items"]
        assert {i["name"] for r in regions for i in r["items"]} == names, who


def test_my_permissions_say_what_each_may_do_somewhere(scoped):
    seen = {who: scoped["call"](who, "GET", "/me/permissions").json() for who in FORBIDDEN}
    assert "deployments:write" in seen["carol"]["somewhere"]
    assert "deployments:write" not in seen["bob"]["somewhere"]
    # Members, roles and activity need the whole workspace: no narrower binding has it.
    assert seen["bob"]["workspace"] == [] and seen["carol"]["workspace"] == []
    owner = scoped["call"]("alice", "GET", "/me/permissions").json()
    assert "members:write" in owner["workspace"]
