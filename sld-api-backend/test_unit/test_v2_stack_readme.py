# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

# ruff: noqa: F811 (pytest fixtures shared from test_v2_stack_repo)

"""A stack's README.md, read with git (mocked) at its branch and folder."""

from collections import OrderedDict

import pytest

from src.stacks.application import stack_source
from src.stacks.infrastructure import git_cli, git_remotes
from src.stacks.infrastructure.http import repo_routes
from test_unit.test_v2_stack_repo import stack  # noqa: F401

REPO = "git://git-examples/sld-examples.git"


@pytest.fixture
def git(monkeypatch):
    """Files of the fake repository; None stands for a blob over the size cap."""
    files: dict[str, str | None] = {}
    calls = []
    monkeypatch.setattr(repo_routes.READMES, "_rows", OrderedDict())
    monkeypatch.setattr(git_remotes.settings, "GIT_TRUSTED_HOSTS", ["git-examples"])

    def ls_remote(remote):
        return [("HEAD", "refs/heads/main"), ("refs/heads/main", "a"), ("refs/heads/dev", "b")]

    def tree(remote, ref, rank):
        calls.append(ref)
        return {p: (t if rank(p) is not None else None) for p, t in files.items()}

    monkeypatch.setattr(git_cli, "ls_remote", ls_remote)
    monkeypatch.setattr(git_cli, "tree_texts", tree)
    return files, calls


def test_the_folders_readme_is_returned_at_the_stacks_branch(acme, git, stack):
    files, calls = git
    files.update({"README.md": "# root", "envs/dev/Readme.md": "# dev", "envs/dev/main.tf": ""})
    sid = stack(REPO, branch="dev")
    out = acme["call"]("alice", "GET", f"/stacks/{sid}/readme")
    assert out.status_code == 200, out.text
    assert out.json() == {"markdown": "# dev"}
    acme["call"]("alice", "GET", f"/stacks/{sid}/readme")
    assert calls == ["dev"]  # cached


@pytest.mark.parametrize(
    "files",
    [{"README.md": "# only at the root"}, {"envs/dev/README.md": None}, {}],
)
def test_absent_or_oversized_readmes_are_404(acme, git, stack, files):
    git[0].update(files)
    sid = stack(REPO)
    assert acme["call"]("alice", "GET", f"/stacks/{sid}/readme").status_code == 404


def test_unknown_stacks_and_callers_without_stacks_read_get_nothing(acme, git, stack):
    git[0]["envs/dev/README.md"] = "# dev"
    sid = stack(REPO)
    assert acme["call"]("alice", "GET", "/stacks/999999/readme").status_code == 404
    assert acme["call"]("bob", "GET", f"/stacks/{sid}/readme").status_code == 403
    assert git[1] == []


def test_readme_rank_reads_only_the_folders_readme():
    rank = stack_source.readme_rank("/envs/dev/")
    assert rank("envs/dev/README.md") == 0 and rank("envs/dev/readme.MD") == 0
    assert rank("README.md") is None and rank("envs/dev/sub/README.md") is None
    assert stack_source.readme_rank("")("Readme.md") == 0
