# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cross-tenant suite for MCP: credential AND user, one workspace, the user's projects."""

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SLD_MCP_DELEGATION_KEY", "test-delegation-key")
os.environ.setdefault("SLD_MCP_DB_URL", "sqlite://")

import server  # noqa: E402
import tenant_scope as ts  # noqa: E402

KEY = b"test-delegation-key"
A, B = "aaaaaaaa-0000-0000-0000-000000000001", "bbbbbbbb-0000-0000-0000-000000000002"


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def delegation(
    user: int, ws: str, projects: list[str], ttl: int = 60, key: bytes = KEY, envs=None
) -> str:
    claims = {"u": user, "w": ws, "p": projects, "exp": time.time() + ttl}
    body = _b64(json.dumps(claims | ({"e": envs} if envs else {})).encode())
    return f"slddu.{body}.{_b64(hmac.new(key, body.encode(), hashlib.sha256).digest())}"


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE assistant_credentials (workspace_id TEXT, key_id TEXT,"
                " secret_hash TEXT)"
            )
        )
        conn.execute(
            text(
                "CREATE TABLE workflows (id INT, name TEXT, squad TEXT, description TEXT,"
                " workspace_id TEXT, project_id TEXT)"
            )  # fmt: skip
        )
        for ws, key_id in ((A, "ka"), (B, "kb")):
            digest = hashlib.sha256(f"secret-{key_id}".encode()).hexdigest()
            conn.execute(
                text("INSERT INTO assistant_credentials VALUES (:w, :k, :h)"),
                {"w": ws, "k": key_id, "h": digest},
            )
            conn.execute(
                text("INSERT INTO workflows VALUES (1, :n, 's', '', :w, NULL)"),
                {"n": f"wf-{key_id}", "w": ws},
            )
    monkeypatch.setattr(server, "engine", engine)
    return engine


def _as(monkeypatch, workspace: str | None, user_token: str):
    monkeypatch.setattr(server, "get_access_token", lambda: type("T", (), {"subject": workspace}))
    monkeypatch.setattr(server, "get_http_headers", lambda include_all: {"x-sld-user": user_token})


def test_a_credential_names_its_workspace_only_with_its_secret(db):
    with db.connect() as conn:
        assert ts.credential_workspace(conn, "sldak_ka.secret-ka") == A
        assert ts.credential_workspace(conn, "sldak_ka.secret-kb") is None
        assert ts.credential_workspace(conn, "sld_personal-key") is None


def test_the_effective_scope_is_the_intersection(db, monkeypatch):
    _as(monkeypatch, A, delegation(7, A, ["*"]))
    assert [r["name"] for r in server.list_workflows()] == ["wf-ka"]
    _as(monkeypatch, A, delegation(7, B, ["*"]))  # A's credential, a user token for B
    assert server.list_workflows() == []
    _as(monkeypatch, A, "")  # the workspace credential alone
    assert server.list_workflows() == []
    _as(monkeypatch, None, delegation(7, A, ["*"]))  # a user token alone
    assert server.list_workflows() == []
    _as(monkeypatch, A, delegation(7, A, ["*"], key=b"forged"))
    assert server.list_workflows() == []
    _as(monkeypatch, A, delegation(7, A, ["*"], ttl=-1))  # expired
    assert server.list_workflows() == []


def test_a_user_bound_to_some_projects_reads_only_those(db, monkeypatch):
    _as(monkeypatch, A, delegation(7, A, []))  # a member with no project
    assert server.list_workflows() == []
    caller = ts.Caller(A, 7, frozenset({"p1"}))
    clause, params = ts.tenant_clause(caller, "t.")
    assert clause == "t.workspace_id = :ws AND t.project_id IN (CAST(:pj0 AS uuid))"
    assert params == {"ws": A, "pj0": "p1"}


def test_no_tool_keeps_the_old_admin_shortcut():
    source = (Path(__file__).resolve().parents[1] / "server.py").read_text()
    assert "ADMIN_ROLES" not in source and "_scope()" not in source


TABLES = {
    "deployments": "id INT, name TEXT, squad TEXT, environment TEXT, stack_name TEXT,"
    " stack_branch TEXT, action TEXT, username TEXT, start_time TEXT, destroy_time TEXT,"
    " environment_id TEXT",
    "stacks": "id INT, stack_name TEXT, git_repo TEXT, branch TEXT, squad_access TEXT,"
    " iac_type TEXT, tf_version TEXT, project_ids TEXT",
    "tasks": "task_id TEXT, task_name TEXT, action TEXT, squad TEXT, created_at TEXT,"
    " deploy_id INT",
    "celery_taskmeta": "id INT, task_id TEXT, status TEXT, traceback TEXT",
    "scan_results": "id INT, provider TEXT, squad TEXT, environment TEXT, status TEXT,"
    " fail_count INT, pass_count INT, created_at TEXT, environment_id TEXT",
    "workflow_runs": "id INT, workflow_id INT, squad TEXT, status TEXT",
}
# (workspace, project, marker, environment): A/p1 is the caller's, A/p2 and B/p1 are
# not; A/p1/pro is another environment of the caller's project.
ROWS = [
    (A, "p1", "mine", "dev"),
    (A, "p2", "other-project", "dev"),
    (B, "p1", "other-workspace", "dev"),
    (A, "p1", "same-project-pro", "pro"),
]


@pytest.fixture
def full(db):
    with db.begin() as conn:
        for table, columns in TABLES.items():
            extra = "" if table in ("stacks", "celery_taskmeta") else ", project_id TEXT"
            ws = "" if table == "celery_taskmeta" else ", workspace_id TEXT"
            conn.execute(text(f"CREATE TABLE {table} ({columns}{ws}{extra})"))
        conn.execute(text("DELETE FROM workflows"))
        for i, (ws, project, marker, env) in enumerate(ROWS):
            values = {"i": i, "m": marker, "w": ws, "p": project, "e": env}
            conn.execute(
                text(
                    "INSERT INTO deployments (id, name, squad, environment, action, workspace_id,"
                    " project_id, environment_id) VALUES (:i, :m, :m, :m, 'Apply', :w, :p, :e)"
                ),
                values,
            )
            conn.execute(
                text(
                    "INSERT INTO stacks (id, stack_name, workspace_id, project_ids)"
                    " VALUES (:i, :m, :w, :pids)"
                ),
                values | {"pids": json.dumps([project])},
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (task_id, task_name, squad, workspace_id, project_id,"
                    " created_at, deploy_id) VALUES (:m, :m, :m, :w, :p, '2026', :i)"
                ),
                values,
            )
            conn.execute(text("INSERT INTO celery_taskmeta VALUES (:i, :m, 'FAILURE', :m)"), values)
            conn.execute(
                text(
                    "INSERT INTO scan_results (id, squad, status, workspace_id, project_id,"
                    " environment_id) VALUES (:i, :m, 'done', :w, :p, :e)"
                ),
                values,
            )
            conn.execute(
                text(
                    "INSERT INTO workflow_runs (id, squad, status, workspace_id, project_id)"
                    " VALUES (:i, :m, 'done', :w, :p)"
                ),
                values,
            )
            conn.execute(text("INSERT INTO workflows VALUES (:i, :m, :m, '', :w, :p)"), values)
    return db


TOOLS = [
    "list_deployments",
    "deployment_stats",
    "list_stacks",
    "list_tasks",
    "task_failures",
    "security_scans",
    "list_workflows",
    "workflow_runs",
]


@pytest.mark.parametrize("tool", TOOLS)
def test_a_member_of_one_project_reads_nothing_of_another_project_or_workspace(
    full, monkeypatch, tool
):
    _as(monkeypatch, A, delegation(7, A, ["p1"]))
    answer = json.dumps(getattr(server, tool)(), default=str)
    assert "mine" in answer
    assert "other-project" not in answer and "other-workspace" not in answer
    _as(monkeypatch, A, delegation(7, A, []))  # no project: nothing at all
    assert "mine" not in json.dumps(getattr(server, tool)(), default=str)


def test_ui_open_deployment_finds_only_the_callers_deployments(full, monkeypatch):
    from ui import UiError

    _as(monkeypatch, A, delegation(7, A, ["p1"]))
    assert server.ui_open_deployment(id=0)["path"] == "/deploys/0"
    assert server.ui_open_deployment(name="MINE")["path"] == "/deploys/0"
    for kwargs in ({"id": 1}, {"id": 2}, {"name": "other-project"}, {"name": "other-workspace"}):
        with pytest.raises(UiError):
            server.ui_open_deployment(**kwargs)


PLACED = {"list_deployments", "deployment_stats", "list_tasks", "task_failures", "security_scans"}


@pytest.mark.parametrize("tool", TOOLS)
def test_an_environment_binding_reads_that_environment_only(full, monkeypatch, tool):
    """B's case: developer on one environment of a project, no whole project."""
    _as(monkeypatch, A, delegation(7, A, [], envs=["p1/dev"]))
    answer = json.dumps(getattr(server, tool)(), default=str)
    for marker in ("other-project", "other-workspace", "same-project-pro"):
        assert marker not in answer, (tool, marker)
    # Rows with a project only (stacks, workflows) stay closed to environment bindings.
    assert ("mine" in answer) == (tool in PLACED), tool


def test_an_environment_of_every_project_reaches_it_in_each(full, monkeypatch):
    _as(monkeypatch, A, delegation(7, A, [], envs=["*/dev"]))
    names = {r["name"] for r in server.list_deployments()}
    assert names == {"mine", "other-project"}


def test_an_old_token_without_environments_reaches_whole_projects_only(full, monkeypatch):
    _as(monkeypatch, A, delegation(7, A, []))
    assert server.list_deployments() == [] and server.list_tasks() == []
