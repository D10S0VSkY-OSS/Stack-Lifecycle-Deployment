# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/apps: the repository, its files and its stack (GitHub faked
at the pinned session), and what is refused before anything is created."""

import json
import re

import pytest

from src.app_templates.domain.app_template import Repository, render
from src.app_templates.infrastructure import github
from src.app_templates.infrastructure.template_files import ROOT, files_of
from src.integrations.infrastructure.models import Integration
from src.integrations.infrastructure.sql_integrations import seal
from src.stacks.infrastructure import git_hosts
from src.stacks.infrastructure.http import routes
from src.stacks.infrastructure.registration import store
from src.tenancy.infrastructure.models import WorkspaceRow

VARIABLES = ("task-1", {"variable": {"region": {}}}, ["region"])
MADE = {
    "id": 77,
    "full_name": "octo/shop",
    "clone_url": "https://github.com/octo/shop.git",
    "html_url": "https://github.com/octo/shop",
    "default_branch": "trunk",
}
APP = {"template": "fastapi", "name": "shop"}


class Answer:
    def __init__(self, body, status=200, scopes=None):
        self._body, self.status_code, self.ok = body, status, status < 400
        self.headers = {"X-OAuth-Scopes": scopes} if scopes is not None else {}

    def json(self):
        return self._body


@pytest.fixture
def hub(monkeypatch):
    """GitHub: `answers` by (method, path), `calls` as (method, path, body, headers)."""
    answers = {
        ("GET", "/user"): Answer({"login": "octo"}, scopes="repo, workflow"),
        ("POST", "/user/repos"): Answer(MADE, 201),
        ("POST", "/orgs/acme/repos"): Answer(MADE, 201),
        ("GET", "/repos/octo/shop/git/ref/heads/trunk"): Answer({"object": {"sha": "c0"}}),
        ("POST", "/repos/octo/shop/git/trees"): Answer({"sha": "t1"}, 201),
        ("POST", "/repos/octo/shop/git/commits"): Answer({"sha": "c1"}, 201),
        ("PATCH", "/repos/octo/shop/git/refs/heads/trunk"): Answer({}),
    }
    calls = []

    class Session:
        def __init__(self, base):
            assert base == "https://api.github.com"
            self.base = base

        def request(self, method, url, headers=None, timeout=None, json=None):
            path = url.removeprefix(self.base)
            calls.append((method, path, json, headers))
            return answers.get((method, path), Answer(None, 404))

    monkeypatch.setattr(git_hosts, "session_for", Session)
    monkeypatch.setattr(github.time, "sleep", lambda _s: None)
    return answers, calls


@pytest.fixture
def git(monkeypatch):
    monkeypatch.setattr(
        routes, "register", lambda db, stack, user, sid: store(db, stack, user, VARIABLES, sid)
    )


@pytest.fixture
def token(acme, sqlite_db):
    ws = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    row = Integration(
        workspace_id=ws.id, name="gh", provider="github", token=seal("gh-token"), squad=["*"]
    )
    sqlite_db.add(row)
    sqlite_db.commit()


def _posted(calls, suffix):
    return next(body for method, path, body, _ in calls if path.endswith(suffix) and body)


def test_an_app_gets_a_private_repository_its_files_and_a_stack(acme, hub, git, token):
    _, calls = hub
    out = acme["call"]("alice", "POST", "/apps", APP)
    assert out.status_code == 201, out.text
    body = out.json()
    assert body["repository_url"] == "https://github.com/octo/shop"
    stack = body["stack"]
    assert (stack["name"], stack["project_path"]) == ("gcp-shop", "infra")
    assert (stack["git_repo"], stack["branch"]) == (MADE["clone_url"], "trunk")
    assert _posted(calls, "/user/repos") == {"name": "shop", "private": True, "auto_init": True}
    files = {f["path"]: f["content"] for f in _posted(calls, "/git/trees")["tree"]}
    assert {"app/main.py", "infra/main.tf", ".github/workflows/deploy.yml"} <= set(files)
    assert "assertion.repository_id == '77'" in files["infra/github.tf"]
    assert "branches: [trunk]" in files[".github/workflows/deploy.yml"]
    assert _posted(calls, "/git/commits")["parents"] == ["c0"]
    assert all(h == {"Authorization": "Bearer gh-token"} for *_, h in calls)
    assert "gh-token" not in out.text


def test_an_organization_gets_it_when_named(acme, hub, git, token):
    _, calls = hub
    assert acme["call"]("alice", "POST", "/apps", APP | {"owner": "acme"}).status_code == 201
    assert _posted(calls, "/orgs/acme/repos")["private"] is True


def _created(calls):
    return [path for method, path, *_ in calls if method != "GET"]


def test_what_can_be_refused_is_refused_before_creating(acme, hub, git, token):
    answers, calls = hub
    call = acme["call"]
    for bad in ("Shop", "-shop", "shop-", "a" * 50, "a/b", "a'b"):
        assert call("alice", "POST", "/apps", APP | {"name": bad}).status_code == 422, bad
    assert call("alice", "POST", "/apps", APP | {"owner": "a/../b"}).status_code == 422
    assert call("alice", "POST", "/apps", APP | {"template": "../x"}).status_code == 422
    answers["GET", "/user"] = Answer({"login": "octo"}, scopes="repo")
    refused = call("alice", "POST", "/apps", APP)
    assert refused.status_code == 403 and "workflow" in refused.text
    taken = {"name": "gcp-shop", "git_repo": "https://git.example.com/x.git"}
    assert call("alice", "POST", "/stacks", taken).status_code == 201
    assert call("alice", "POST", "/apps", APP).status_code == 409
    assert _created(calls) == []


def test_without_an_integration_or_its_permission_nothing_is_called(acme, hub, git):
    _, calls = hub
    out = acme["call"]("alice", "POST", "/apps", APP)
    assert out.status_code == 422 and "GITHUB_NOT_CONNECTED" in out.text
    team = acme["call"]("alice", "POST", "/projects", {"name": "Team"}).json()
    acme["grant"]("bob", "devops", project_id=team["id"])
    assert acme["call"]("bob", "POST", "/apps", APP).status_code == 403
    assert acme["call"]("bob", "POST", "/apps", APP | {"projects": ["team"]}).status_code == 403
    assert calls == []


def test_a_taken_repository_is_a_conflict(acme, hub, git, token):
    hub[0]["POST", "/user/repos"] = Answer({}, 422)
    assert acme["call"]("alice", "POST", "/apps", APP).status_code == 409


def test_a_failure_halfway_names_the_repository_and_deletes_nothing(acme, hub, git, token):
    answers, calls = hub
    answers["POST", "/repos/octo/shop/git/trees"] = Answer({}, 404)
    out = acme["call"]("alice", "POST", "/apps", APP)
    assert out.status_code == 422 and "APP_INCOMPLETE" in out.text
    assert "https://github.com/octo/shop" in out.text
    assert not [m for m, *_ in calls if m == "DELETE"]


@pytest.mark.parametrize("template", sorted(p.name for p in ROOT.iterdir() if p.name != "shared"))
def test_every_template_is_complete_once_rendered(template):
    files = render(files_of(template), "shop", Repository(1, "o/shop", "c", "w", "main"))
    assert {"README.md", "app/Dockerfile", "infra/variables.tf"} <= set(files)
    assert not re.search(r"__[A-Z]+(_[A-Z]+)*__", json.dumps(files))
