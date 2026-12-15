# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The scan worker's raw SQL under row-level security, as the app role."""

import importlib.util
import pathlib
import sys

import pytest
from sqlalchemy import text

from test_unit.test_rls import _seed, pg  # noqa: F401  (fixture)

WORKER = pathlib.Path(__file__).parents[2] / "sld-prowler-worker" / "worker.py"


@pytest.fixture
def worker(pg, monkeypatch):  # noqa: F811
    owner, app = pg
    monkeypatch.setenv("DB_ENGINE", "postgresql+psycopg")
    spec = importlib.util.spec_from_file_location("sld_prowler_worker", WORKER)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    module._engine = app
    return owner, module


def _scan(owner, workspace_id) -> int:
    with owner.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO scan_results (workspace_id, provider, scanner, squad,"
                " environment, status, username, created_at)"
                " VALUES (:ws, 'iac', 'checkov', 'p', 'e', 'PENDING', 'u', now())"
                " RETURNING id"
            ),
            {"ws": workspace_id},
        ).scalar()


def _status(owner, scan_id) -> str:
    with owner.connect() as conn:
        return conn.execute(
            text("SELECT status FROM scan_results WHERE id = :id"), {"id": scan_id}
        ).scalar()


def test_a_job_writes_its_own_workspace_row(worker):
    owner, module = worker
    a, _b = _seed(owner)
    scan = _scan(owner, a)
    module._update(a, scan, status="RUNNING")
    assert _status(owner, scan) == "RUNNING"


def test_a_job_cannot_touch_another_workspace(worker):
    owner, module = worker
    a, b = _seed(owner)
    scan = _scan(owner, b)
    module._update(a, scan, status="RUNNING")  # wrong workspace: 0 rows
    assert _status(owner, scan) == "PENDING"
    with pytest.raises(RuntimeError, match="Stack not found"):
        module._stack_source(a, _stack_of(owner, b))


def test_a_payload_without_workspace_is_refused(worker):
    _owner, module = worker
    with pytest.raises(module.MissingWorkspace):
        module.iac_scan({"scan_id": 1, "stack_id": 1})


def _stack_of(owner, workspace_id) -> int:
    with owner.connect() as conn:
        return conn.execute(
            text("SELECT id FROM stacks WHERE workspace_id = :ws"), {"ws": workspace_id}
        ).scalar()
