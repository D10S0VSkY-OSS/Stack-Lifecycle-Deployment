# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/integrations (cross-tenant cases live in the suite)."""

from src.integrations.infrastructure.http import routes
from src.integrations.infrastructure.models import Integration
from src.shared.security.vault import decrypt

GIT = {"name": "git", "provider": "github", "token": "ghp_secret", "extra": {"org": "acme"}}


def test_crud_never_echoes_a_secret_and_keeps_an_omitted_token(acme, sqlite_db):
    call = acme["call"]
    created = call("alice", "POST", "/integrations", GIT)
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith(f"/integrations/{body['id']}")
    assert "ghp_secret" not in created.text and "token" not in body
    assert body["has_token"] and body["extra_keys"] == ["org"] and body["projects"] == ["*"]
    assert call("alice", "POST", "/integrations", GIT).status_code == 409
    changed = call("alice", "PATCH", f"/integrations/{body['id']}", {"username": "bot"})
    assert changed.json()["username"] == "bot"
    row = sqlite_db.get(Integration, int(body["id"]))
    sqlite_db.refresh(row)
    assert decrypt(row.token) == "ghp_secret"
    assert call("alice", "DELETE", f"/integrations/{body['id']}").status_code == 204
    assert call("alice", "GET", f"/integrations/{body['id']}").status_code == 404


def test_projects_become_squads(acme):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    created = call("alice", "POST", "/integrations", GIT | {"projects": ["team"]}).json()
    assert created["projects"] == ["team"]
    missing = call("alice", "POST", "/integrations", GIT | {"name": "x", "projects": ["nope"]})
    assert missing.status_code == 404


def test_a_project_binding_is_not_enough(acme):
    call = acme["call"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    acme["grant"]("bob", "devops", project_id=team["id"])
    assert call("bob", "GET", "/integrations").status_code == 403
    acme["grant"]("carol", "devops")
    assert call("carol", "GET", "/integrations").status_code == 200


def test_check_uses_the_stored_token(acme, monkeypatch):
    seen = {}

    def fake(provider, token, base_url, username):
        seen.update(provider=provider, token=token)
        return {"ok": True, "detail": "fine"}

    monkeypatch.setattr(routes, "test_connection", fake)
    created = acme["call"]("alice", "POST", "/integrations", GIT).json()
    checked = acme["call"]("alice", "POST", f"/integrations/{created['id']}/checks")
    assert checked.json() == {"ok": True, "detail": "fine"}
    assert seen == {"provider": "github", "token": "ghp_secret"}


def test_a_token_never_serves_another_workspace(sqlite_db):
    """resolve_git_token reads the session's workspace only; unbound, it reads none."""
    import uuid

    from src.integrations.infrastructure.git_token import resolve_git_token
    from src.shared.security.vault import encrypt
    from src.tenancy.infrastructure.models import WorkspaceRow
    from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace

    a, b = uuid.uuid4(), uuid.uuid4()
    sqlite_db.add_all(
        [WorkspaceRow(id=a, slug="a", name="A"), WorkspaceRow(id=b, slug="b", name="B")]
    )
    token = encrypt("b-secret")
    sqlite_db.add(
        Integration(workspace_id=b, name="g", provider="github", token=token, squad=["*"])
    )
    sqlite_db.commit()
    repo = "https://github.com/b/private.git"
    assert resolve_git_token(sqlite_db, repo, "team") == ""  # no workspace: nothing
    bind_workspace(sqlite_db, a)
    assert resolve_git_token(sqlite_db, repo, "team") == ""
    bind_workspace(sqlite_db, b)
    assert resolve_git_token(sqlite_db, repo, "team") == "b-secret"
    sqlite_db.info.pop(SCOPE)


def test_a_private_or_plain_http_base_url_is_refused(acme, monkeypatch):
    from src.integrations.infrastructure import safe_http

    def resolve(host, port, proto=0):
        if host[0].isdigit():
            return [(2, 1, 6, "", (host, port))]
        return [
            (2, 1, 6, "", ("169.254.169.254" if host == "meta.example" else "140.82.112.3", port))
        ]

    monkeypatch.setattr(safe_http.socket, "getaddrinfo", resolve)
    call = acme["call"]
    for url in ("http://140.82.112.3", "https://127.0.0.1", "https://meta.example"):
        refused = call("alice", "POST", "/integrations", GIT | {"base_url": url})
        assert refused.status_code == 422, url
        assert refused.json()["error"]["code"] == "UNSAFE_BASE_URL"
    assert (
        call(
            "alice", "POST", "/integrations", GIT | {"base_url": "https://git.example"}
        ).status_code
        == 201
    )


def test_the_probe_is_pinned_and_echoes_nothing(monkeypatch):
    from src.integrations.infrastructure import safe_http
    from src.integrations.infrastructure.connection_test import test_connection

    monkeypatch.setattr(
        safe_http.socket, "getaddrinfo", lambda h, p, proto=0: [(2, 1, 6, "", ("10.0.0.5", p))]
    )
    assert test_connection("grafana", "t", "https://grafana.example", None) == {
        "ok": False,
        "detail": "The base URL must be a public https address",
    }
    sent = {}

    def fake_send(self, request, **kwargs):
        sent.update(url=request.url, host=request.headers["Host"], redirects=kwargs)
        raise safe_http.requests.ConnectionError("internal detail 10.1.2.3")

    monkeypatch.setattr(
        safe_http.socket, "getaddrinfo", lambda h, p, proto=0: [(2, 1, 6, "", ("140.82.112.3", p))]
    )
    monkeypatch.setattr(safe_http._ServerName, "send", fake_send)
    answer = test_connection("github", "t", None, None)
    assert answer == {"ok": False, "detail": "Request failed"}
    assert sent["url"].startswith("https://140.82.112.3:443/") and sent["host"] == "api.github.com"


def test_moving_the_endpoint_needs_a_new_token(acme, monkeypatch):
    from src.integrations.infrastructure import safe_http

    monkeypatch.setattr(
        safe_http.socket, "getaddrinfo", lambda h, p, proto=0: [(2, 1, 6, "", ("140.82.112.3", p))]
    )
    call = acme["call"]
    created = call("alice", "POST", "/integrations", GIT).json()
    path = f"/integrations/{created['id']}"
    moved = call("alice", "PATCH", path, {"base_url": "https://evil.example"})
    assert moved.status_code == 422 and moved.json()["error"]["code"] == "TOKEN_REQUIRED"
    renewed = call("alice", "PATCH", path, {"base_url": "https://evil.example", "token": "new"})
    assert renewed.status_code == 200
