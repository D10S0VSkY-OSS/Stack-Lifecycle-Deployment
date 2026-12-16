# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Shared test setup for the unit tests.

These tests import the FastAPI app / settings, which constructs the SQLAlchemy
engine at import time. Point it at a pure-Python driver (PyMySQL) with a dummy
URL so importing never needs a real database or the C MySQLdb driver. The engine
is created lazily and never actually connects for these tests.
"""

import os

os.environ.setdefault("SQLALCHEMY_DATABASE_URL", "mysql+pymysql://test:test@localhost/test")
# Platform config is fail-closed (config/api.py): supply dummy-but-valid secrets
# so importing settings during tests doesn't raise. These are test-only values.
os.environ.setdefault("SLD_SECRET_KEY", "test-secret-key-0123456789abcdef0123456789abcdef")
os.environ.setdefault("SLD_SECRET_VAULT", "uXAtKzXCl9zmUl7Yr7veoSIhcgSavg4k2SJb2sMdLG4=")


import pytest  # noqa: E402


def _import_every_model():
    from src.activity_logs.infrastructure import models as _activity  # noqa: F401
    from src.appsettings.infrastructure import models as _appsettings  # noqa: F401
    from src.assistant.infrastructure import mcp_tokens as _mcp_tokens  # noqa: F401
    from src.assistant.infrastructure import models as _assistant  # noqa: F401
    from src.assistant.infrastructure import workspace_credentials as _credentials  # noqa: F401
    from src.aws.infrastructure import models as _aws  # noqa: F401
    from src.azure.infrastructure import models as _azure  # noqa: F401
    from src.branding.infrastructure import models as _branding  # noqa: F401
    from src.budgets.infrastructure import models as _budgets  # noqa: F401
    from src.cloud_accounts.infrastructure import models as _cloud_accounts  # noqa: F401
    from src.custom_providers.infrastructure import models as _custom  # noqa: F401
    from src.dashboards.infrastructure import models as _dashboards  # noqa: F401
    from src.deploy.infrastructure import models as _deploy  # noqa: F401
    from src.deploy.infrastructure import power_states as _power  # noqa: F401
    from src.gcp.infrastructure import models as _gcp  # noqa: F401
    from src.identity.infrastructure import models as _identity  # noqa: F401
    from src.identity.infrastructure import sso_models as _sso  # noqa: F401
    from src.integrations.infrastructure import models as _integrations  # noqa: F401
    from src.opa_policies.infrastructure import models as _opa  # noqa: F401
    from src.policies.infrastructure import models as _policies  # noqa: F401
    from src.roles.infrastructure import models as _roles  # noqa: F401
    from src.scans.infrastructure import models as _scans  # noqa: F401
    from src.scheduler.infrastructure import models as _scheduler  # noqa: F401
    from src.stack_forms.infrastructure import models as _stack_forms  # noqa: F401
    from src.stacks.infrastructure import models as _stacks  # noqa: F401
    from src.tasks.infrastructure import models as _tasks  # noqa: F401
    from src.tenancy.infrastructure import invitation_models as _invitations  # noqa: F401
    from src.tenancy.infrastructure import models as _tenancy  # noqa: F401
    from src.users.infrastructure import models as _users  # noqa: F401
    from src.webhooks.infrastructure import models as _webhooks  # noqa: F401
    from src.workflows.infrastructure import models as _workflows  # noqa: F401


@pytest.fixture
def sqlite_engine():
    """A private in-memory engine with every SLD table; never the configured database."""
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool

    from config.database import Base

    _import_every_model()
    # Sync routes run in a thread pool: let TestClient share the connection.
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sqlite_sessions(sqlite_engine):
    from sqlalchemy.orm import sessionmaker

    return sessionmaker(bind=sqlite_engine, autoflush=False)


@pytest.fixture
def sqlite_db(sqlite_sessions):
    """A throwaway in-memory database with every SLD table, for SQL store tests."""
    session = sqlite_sessions()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(params=["sqlite", "postgres"])
def blank(request, sqlite_engine):  # sqlite_engine: imports every model
    """An empty database for the bootstrap tests (see test_unit/legacy_schema.py)."""
    from test_unit.legacy_schema import database

    made = database(request.param)
    yield made
    made.dispose()


@pytest.fixture
def engine(blank):
    """blank with today's schema."""
    from config.database import Base

    Base.metadata.create_all(blank)
    return blank


@pytest.fixture
def v1_db(sqlite_db):
    """sqlite_db bound to one workspace, as a v1 request session is."""
    import uuid

    from src.tenancy.infrastructure.models import WorkspaceRow
    from src.tenancy.infrastructure.v1_scope import bind_workspace

    workspace = WorkspaceRow(id=uuid.uuid4(), slug="v1", name="v1")
    sqlite_db.add(workspace)
    sqlite_db.commit()
    bind_workspace(sqlite_db, workspace.id)
    return sqlite_db


@pytest.fixture
def v2_client(sqlite_sessions):
    """/api/v2 mounted as in main.py, on the private SQLite database."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.composition.api_v2 import PREFIX, build_v2
    from src.shared_kernel.application.idempotency import MemoryIdempotency

    root = FastAPI()
    root.mount(PREFIX, build_v2(sqlite_sessions, idempotency=MemoryIdempotency()))
    return TestClient(root)


@pytest.fixture
def make_user(sqlite_db):
    """Create a user and answer (row, bearer headers)."""
    from src.users.application.tokens import TokenCreate
    from src.users.infrastructure.models import User

    def create(name: str, roles=("developer",), squads=("squad1",), active=True):
        user = User(
            username=name,
            fullname=name,
            email=f"{name}@example.com",
            password="x",
            role=list(roles),
            squad=list(squads),
            is_active=active,
        )
        sqlite_db.add(user)
        sqlite_db.commit()
        token = TokenCreate(user.id).create_access_token()
        return user, {"Authorization": f"Bearer {token}"}

    return create


@pytest.fixture
def acme(v2_client, sqlite_db, make_user):
    """/api/v2 workspace acme: alice owns it; bob and carol are members with no binding yet."""
    import uuid

    from src.composition.api_v2 import PREFIX
    from src.tenancy.infrastructure.models import WorkspaceMemberRow

    alice, alice_h = make_user("alice")
    v2_client.post(f"{PREFIX}/workspaces", json={"name": "Acme"}, headers=alice_h)
    base = f"{PREFIX}/workspaces/acme"
    people = {"alice": (alice, alice_h)}
    for name in ("bob", "carol"):
        user, headers = make_user(name)
        people[name] = (user, headers)
    workspace_id = v2_client.get(base, headers=alice_h).json()["id"]
    for name in ("bob", "carol"):
        sqlite_db.add(
            WorkspaceMemberRow(workspace_id=uuid.UUID(workspace_id), user_id=people[name][0].id)
        )
    sqlite_db.commit()

    def call(who, method, path, body=None, headers=None):
        auth = headers or people[who][1]
        return v2_client.request(method, base + path, json=body, headers=auth)

    def member_id(who):
        members = call("alice", "GET", "/members").json()["items"]
        return next(m["id"] for m in members if m["username"] == who)

    def grant(who, role, **scope):
        response = call(
            "alice", "POST", f"/members/{member_id(who)}/bindings", {"role": role, **scope}
        )
        assert response.status_code == 201, response.text
        return response.json()

    return {"call": call, "member_id": member_id, "grant": grant, "people": people}
