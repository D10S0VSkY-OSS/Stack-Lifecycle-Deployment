# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

# ruff: noqa: F811 (pytest fixtures shared from test_v2_git_discovery)

"""Branches, tfvars and versions a new deployment picks from its stack's repository
(HTTP mocked at the pinned session; cross-tenant cases live in the suite)."""

import pytest

from src.stacks.application import stack_repo
from src.stacks.infrastructure.http import routes
from src.stacks.infrastructure.registration import store

# The HTTP seam and the integration tokens are git discovery's fixtures.
from test_unit.test_v2_git_discovery import http, tokens  # noqa: F401

VARIABLES = ("task-1", {"variable": {}}, [])


@pytest.fixture
def stack(acme, monkeypatch):
    def make(git_repo, **extra):
        monkeypatch.setattr(
            routes, "register", lambda db, s, user, sid: store(db, s, user, VARIABLES, sid)
        )
        body = {"name": "aws_vpc", "git_repo": git_repo, "project_path": "envs/dev", **extra}
        created = acme["call"]("alice", "POST", "/stacks", body)
        assert created.status_code == 201, created.text
        return created.json()["id"]

    return make


def test_github_branches_default_to_the_stacks_and_use_the_token(acme, tokens, http, stack):
    calls, answers = http
    sid = stack("https://github.com/acme/infra.git", branch="dev")
    answers["/repos/acme/infra/branches"] = [{"name": "main"}, {"name": "dev"}]
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/branches")
    assert out.status_code == 200, out.text
    assert out.json() == {"default": "dev", "branches": ["dev", "main"]}
    assert calls[0][0] == "https://api.github.com"
    assert calls[0][2] == {"Authorization": "Bearer gh-token"}


def test_gitlab_branches_fall_back_to_the_flagged_default(acme, tokens, http, stack):
    calls, answers = http
    sid = stack("https://git.example.com/infra/net.git", branch="gone")
    answers["/projects/infra%2Fnet/repository/branches"] = [
        {"name": "main", "default": True},
        {"name": "feature/x"},
    ]
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/branches").json()
    assert out == {"default": "main", "branches": ["feature/x", "main"]}
    assert calls[0][2] == {"PRIVATE-TOKEN": "gl-token"}


def test_tfvars_lists_files_directly_under_the_path(acme, tokens, http, stack):
    _, answers = http
    sid = stack("https://github.com/acme/infra.git")
    answers["/repos/acme/infra/git/trees/feat%2Fa"] = {
        "tree": [
            {"path": "envs/dev/dev.tfvars", "type": "blob"},
            {"path": "envs/dev/prod.tfvars.json", "type": "blob"},
            {"path": "envs/dev/deep/x.tfvars", "type": "blob"},
            {"path": "envs/dev/main.tf", "type": "blob"},
            {"path": "root.tfvars", "type": "blob"},
        ]
    }
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/tfvars?branch=feat/a")
    assert out.json() == {
        "branch": "feat/a",
        "path": "envs/dev",
        "files": ["dev.tfvars", "prod.tfvars.json"],
    }
    root = acme["call"]("alice", "GET", f"/stacks/{sid}/tfvars?branch=feat/a&path=").json()
    assert root["files"] == ["root.tfvars"]


def test_repos_outside_the_rules_are_refused_before_any_call(acme, tokens, http, stack):
    calls, _ = http
    local = stack("git://git-examples/sld-examples.git")
    assert acme["call"]("alice", "GET", f"/stacks/{local}/branches").status_code == 422
    assert acme["call"]("alice", "GET", f"/stacks/{local}/tfvars").status_code == 422
    assert calls == []
    bad = acme["call"]("alice", "GET", f"/stacks/{local}/tfvars?branch=a;rm")
    assert bad.status_code == 422


def test_unknown_hosts_are_403_and_get_no_token(acme, tokens, http, stack):
    calls, _ = http
    sid = stack("https://evil.example.org/acme/infra.git")
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/branches")
    assert out.status_code == 403 and out.json()["error"]["code"] == "UNSAFE_HOST"
    assert calls == []


def test_versions_put_the_stacks_first_and_survive_a_refusal(acme, tokens, http, stack):
    _, answers = http
    sid = stack("git://git-examples/x.git", tf_version="1.6.5")
    answers["/repos/hashicorp/terraform/releases"] = [
        {"tag_name": "v1.9.0"},
        {"tag_name": "v1.10.0-rc1", "prerelease": True},
        {"tag_name": "v1.6.5"},
    ]
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/versions").json()
    assert out == {"default": "1.6.5", "versions": ["1.6.5", "1.9.0"]}
    answers.clear()  # GitHub refuses (rate limit): 404/403 read as None
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/versions").json()
    assert out == {"default": "1.6.5", "versions": ["1.6.5"]}


def test_a_reader_of_another_project_does_not_see_the_stack(acme, tokens, http, stack):
    calls, _ = http
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    other = call("alice", "POST", "/projects", {"name": "Other"}).json()
    sid = stack("https://github.com/acme/infra.git", projects=["other"])
    acme["grant"]("bob", "devops", project_id=call("alice", "GET", "/projects/team").json()["id"])
    for op in ("branches", "tfvars", "versions"):
        assert call("bob", "GET", f"/stacks/{sid}/{op}").status_code == 404
    assert calls == [] and other


def test_pure_helpers():
    assert stack_repo.tfvars_in(["a.tfvars", "x/b.tfvars"], "/") == ["a.tfvars"]
    assert stack_repo.release_versions([{"tag_name": "v1"}, {"draft": True, "tag_name": "v2"}]) == [
        "1"
    ]
    assert stack_repo.provider_of("github.com") == "github"
    assert stack_repo.provider_of("git.example.com") == "gitlab"


def test_the_workspace_token_needs_integrations_read(acme, tokens, http, stack):
    calls, answers = http
    call = acme["call"]
    sid = stack("https://github.com/acme/infra.git")
    role = {"key": "reader", "name": "Reader", "permissions": ["stacks:read"]}
    assert call("alice", "POST", "/roles", role).status_code == 201
    acme["grant"]("bob", "reader")
    for op in ("branches", "tfvars"):
        refused = call("bob", "GET", f"/stacks/{sid}/{op}")
        assert refused.status_code == 403, refused.text
    assert calls == []
    answers["/repos/hashicorp/terraform/releases"] = [{"tag_name": "v1.9.0"}]
    assert call("bob", "GET", f"/stacks/{sid}/versions").status_code == 200
    assert calls[-1][2] == {}  # releases are read without the workspace's token


@pytest.mark.parametrize(
    "repo",
    [
        "https://github.com/acme/../admin.git",
        "https://github.com/acme/infra/extra.git",
        "https://git.example.com/group/../x.git",
    ],
)
def test_repo_paths_that_would_steer_the_api_are_refused(acme, tokens, http, stack, repo):
    calls, _ = http
    sid = stack(repo)
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/branches")
    assert out.status_code == 422, out.text
    assert calls == []


@pytest.mark.parametrize("query", ["branch=..", "branch=a/../b", "path=../x", "path=a/./b"])
def test_dot_segments_in_branch_or_path_are_refused(acme, tokens, http, stack, query):
    calls, _ = http
    sid = stack("https://github.com/acme/infra.git")
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/tfvars?{query}")
    assert out.status_code == 422, out.text
    assert calls == []
