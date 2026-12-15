# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v2 git discovery on GitHub and GitLab: allowed hosts only, the URL parsed once,
the token only for its integration's exact origin (HTTP mocked at the pinned session)."""

import pytest

from src.integrations.infrastructure.models import Integration
from src.integrations.infrastructure.sql_integrations import seal
from src.stacks.infrastructure import git_hosts
from src.tenancy.infrastructure.models import WorkspaceRow


class FakeResponse:
    def __init__(self, body, status=200):
        self._body, self.status_code, self.ok = body, status, status < 400

    def json(self):
        return self._body


@pytest.fixture
def http(monkeypatch):
    """Answers by path suffix; records (pinned base, url, headers)."""
    calls, answers = [], {}

    class Session:
        def __init__(self, base):
            self.base = base

        def request(self, method, url, params=None, headers=None, timeout=None):
            calls.append((self.base, url, dict(headers or {})))
            path = url.removeprefix(self.base)
            return next(
                (FakeResponse(b) for k, b in answers.items() if path.endswith(k)),
                FakeResponse(None, 404),
            )

    monkeypatch.setattr(git_hosts, "session_for", Session)
    return calls, answers


@pytest.fixture
def tokens(acme, sqlite_db):
    ws = sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one()
    sqlite_db.add_all(
        [
            Integration(workspace_id=ws.id, name="gh", provider="github", token=seal("gh-token")),
            Integration(
                workspace_id=ws.id,
                name="gl",
                provider="gitlab",
                base_url="https://git.example.com",
                token=seal("gl-token"),
            ),
        ]
    )
    sqlite_db.commit()


def test_github_tree_with_the_workspace_token(acme, tokens, http):
    calls, answers = http
    answers["/repos/acme/infra/git/trees/main"] = {
        "tree": [
            {"path": "envs/dev/main.tf", "type": "blob"},
            {"path": "README.md", "type": "blob"},
        ]
    }
    url = "/git-trees?provider=github&repo_url=https://github.com/acme/infra"
    out = acme["call"]("alice", "GET", url)
    assert out.status_code == 200, out.text
    assert out.json()["stacks"] == [{"path": "envs/dev", "name": "dev", "iac_type": "terraform"}]
    assert calls[0][0] == "https://api.github.com"
    assert calls[0][2] == {"Authorization": "Bearer gh-token"}


def test_gitlab_repos_on_a_self_hosted_integration(acme, tokens, http):
    calls, answers = http
    answers["/groups/infra/projects"] = [
        {
            "name": "net",
            "path_with_namespace": "infra/net",
            "http_url_to_repo": "https://git.example.com/infra/net.git",
        },
        {"name": "web", "path_with_namespace": "infra/web"},
    ]
    url = "/git-repos?provider=gitlab&host=https://git.example.com&namespace=infra&pattern=n*"
    out = acme["call"]("alice", "GET", url)
    assert [r["name"] for r in out.json()] == ["net"]
    assert calls[0][0] == "https://git.example.com/api/v4"
    assert calls[0][2] == {"PRIVATE-TOKEN": "gl-token"}


@pytest.mark.parametrize(
    "repo_url",
    [
        "https://169.254.169.254/a/b",  # not an integration host
        "http://git.example.com/a/b",  # not https
        "https://git.example.com:8443/a/b",  # a port the integration does not use
        "https://user:pw@git.example.com/a/b",  # credentials in the URL
        "https://git.example.com@evil.test/a/b",  # parser differential bait
        "https://github.com/a/b",  # github.com is not a GitLab host
    ],
)
def test_anything_but_an_allowed_origin_is_refused_before_any_call(acme, tokens, http, repo_url):
    out = acme["call"]("alice", "GET", f"/git-trees?provider=gitlab&repo_url={repo_url}")
    assert out.status_code in (403, 422), out.text
    assert http[0] == []


def test_gitlab_com_gets_no_self_hosted_token(acme, tokens, http):
    calls, answers = http
    answers["/repository/tree"] = [{"path": "main.tf", "type": "blob"}]
    out = acme["call"]("alice", "GET", "/git-trees?provider=gitlab&repo_url=https://gitlab.com/a/b")
    assert out.json()["has_token"] is False and calls[0][2] == {}


def test_discovery_needs_integrations_read(acme, tokens, http):
    acme["grant"]("bob", "developer")
    url = "/git-repos?provider=github&namespace=acme"
    assert acme["call"]("bob", "GET", url).status_code == 403
    assert http[0] == []
