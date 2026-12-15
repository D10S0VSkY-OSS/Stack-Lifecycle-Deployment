# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""git_token injection for private-repo cloning (pure URL rewrite)."""

from src.worker.providers.hashicorp.artifact import authed_repo_url


def test_no_token_is_unchanged():
    assert authed_repo_url("https://github.com/org/repo", "") == "https://github.com/org/repo"


def test_https_token_is_injected():
    out = authed_repo_url("https://github.com/org/repo", "ghp_abc")
    assert out == "https://oauth2:ghp_abc@github.com/org/repo"


def test_self_hosted_gitlab_https():
    out = authed_repo_url("https://gitlab.company.com/team/repo.git", "glpat-x")
    assert out == "https://oauth2:glpat-x@gitlab.company.com/team/repo.git"


def test_ssh_url_is_untouched():
    url = "git@github.com:org/repo.git"
    assert authed_repo_url(url, "tok") == url


def test_url_with_existing_userinfo_is_untouched():
    url = "https://user:pass@github.com/org/repo"
    assert authed_repo_url(url, "tok") == url
