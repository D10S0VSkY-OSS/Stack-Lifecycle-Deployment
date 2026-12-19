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


def _public_dns(monkeypatch, address="140.82.112.3"):
    """Every name resolves to `address`, except the 10.0.0.5 literal."""
    from src.worker.security import git_target

    def resolve(host, port, **_):
        return [(0, 0, 0, "", (host if host[0].isdigit() else address, port))]

    monkeypatch.setattr(git_target.socket, "getaddrinfo", resolve)


def _clone_with(tmp_path, monkeypatch, make):
    """clone() over a fake git that lays out the repo with `make(base)`."""
    import subprocess

    from src.worker.domain.entities.worker import RepoParams
    from src.worker.providers.hashicorp import artifact

    base = tmp_path / "run"
    seen = {}

    def git(argv, **kw):
        seen.setdefault("calls", []).append((argv, kw["env"]))
        seen["env"] = kw["env"]
        if argv[1] == "clone":
            base.mkdir()
            make(base)
        out = "submodule.m.url https://10.0.0.5/x.git\n" if argv[1] == "config" else ""
        return subprocess.CompletedProcess(argv, 0, out, "")

    _public_dns(monkeypatch)
    monkeypatch.setattr(artifact, "fresh", lambda _identity: str(base))
    monkeypatch.setattr(artifact.subprocess, "run", git)
    params = RepoParams(
        git_repo="https://github.com/a/b.git", name="n", stack_name="s", environment="e",
        squad="q", branch="main", workspace_id="ws",
    )  # fmt: skip
    return artifact.clone(params), base, seen


def test_a_repo_linking_outside_itself_is_refused_and_removed(tmp_path, monkeypatch):
    secret = tmp_path / "environ"
    secret.write_text("VAULT_KEY=topsecret")

    def make(base):
        (base / "variables.tf").symlink_to(secret)
        (base / "mods").symlink_to(tmp_path)

    result, base, _ = _clone_with(tmp_path, monkeypatch, make)
    assert result["rc"] == 1 and "links outside" in result["stdout"]
    assert "topsecret" not in str(result) and not base.exists()


def test_links_inside_the_repo_are_kept_and_git_follows_no_redirect(tmp_path, monkeypatch):
    def make(base):
        (base / "main.tf").write_text("")
        (base / "alias.tf").symlink_to(base / "main.tf")

    result, _, seen = _clone_with(tmp_path, monkeypatch, make)
    assert result["rc"] == 0
    assert seen["env"]["GIT_CONFIG_KEY_0"] == "http.followRedirects"
    assert seen["env"]["GIT_CONFIG_VALUE_0"] == "false"
    # The host is pinned to the address checked now, not whatever DNS says later.
    assert seen["env"]["GIT_CONFIG_VALUE_1"] == "github.com:443:140.82.112.3"


def test_a_submodule_on_a_private_address_is_refused(tmp_path, monkeypatch):
    def make(base):
        (base / ".gitmodules").write_text("")

    result, _, seen = _clone_with(tmp_path, monkeypatch, make)
    assert result["rc"] == 1 and "10.0.0.5" in result["stdout"]
    assert not any(argv[1] == "-C" for argv, _ in seen["calls"])


def test_a_repo_on_a_private_address_is_never_cloned(monkeypatch):
    import pytest

    from src.worker.security.git_target import GitRefused, git_env

    _public_dns(monkeypatch, address="169.254.169.254")
    with pytest.raises(GitRefused):
        git_env(["https://metadata.example.com/a.git"])
    for url in ("git@github.com:a/b.git", "file:///etc", "ext::sh -c id", "git://evil/a"):
        with pytest.raises(GitRefused):
            git_env([url])


def test_a_project_path_never_leaves_the_run_dir():
    import pytest

    from src.worker.tasks.helpers.run_dir import base_dir

    with pytest.raises(ValueError):
        base_dir("ws:s:n:e", "../other")
    assert base_dir("ws:s:n:e", "infra/vpc").endswith("/infra/vpc")


def test_tenant_variables_never_steer_the_workers_own_clients():
    from src.worker.security.providers_credentials import tenant_may_set

    for name in (
        "AWS_ENDPOINT_URL_STS",
        "aws_endpoint_url",
        "HTTPS_PROXY",
        "GIT_CONFIG_COUNT",
        "LD_PRELOAD",
    ):
        assert not tenant_may_set(name)
    assert tenant_may_set("TF_VAR_region") and tenant_may_set("AWS_REGION")
