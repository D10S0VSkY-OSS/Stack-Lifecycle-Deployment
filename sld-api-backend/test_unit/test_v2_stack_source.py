# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

# ruff: noqa: F811 (pytest fixtures shared from test_v2_git_discovery)

"""Stack form inference: refs, IaC folders and versions of a repository read with git.
Detection is pure; admission and the routes are checked with git mocked, and the git
reader itself against a real local repository."""

import io
import os
import subprocess
from collections import OrderedDict

import pytest

from src.shared_kernel.domain.errors import ForbiddenError, ValidationFailedError
from src.stacks.application import stack_source
from src.stacks.domain.iac_markers import Folder, engine_of, suggested_name
from src.stacks.domain.tool_versions import pinned, resolve
from src.stacks.infrastructure import git_cli, git_remotes
from src.stacks.infrastructure.http import inference_routes
from test_unit.test_v2_git_discovery import http, tokens  # noqa: F401


@pytest.mark.parametrize(
    "path,names,engine",
    [
        ("terragrunt-s3", {"terragrunt.hcl": "", "main.tf": ""}, "terragrunt"),
        ("pulumi-sqs", {"Pulumi.yaml": "runtime: yaml"}, "pulumi"),
        ("app", {"cdk.json": "{}", "x.json": "AWSTemplateFormatVersion"}, "cdk"),
        ("live/opentofu/vpc", {"main.tf": ""}, "tofu"),
        ("vpc", {"main.tf": ""}, "terraform"),
        ("cfn", {"stack.yaml": "AWSTemplateFormatVersion: '2010-09-09'"}, "cloudformation"),
        ("web", {"site.yml": "- hosts: web\n  roles: [nginx]"}, "ansible"),
        ("ops", {"ansible.cfg": "", "notes.yml": "a: 1"}, "ansible"),
        ("db", {"main.yml": "- name: Databases\n  hosts: db\n  tasks: []"}, "ansible"),
        ("all", {"site.yaml": "- import_playbook: db.yml"}, "ansible"),
        ("ing", {"i.yaml": "spec:\n  tls:\n    - hosts:\n        - a.example.com"}, None),
        ("k8s", {"deploy.yaml": "kind: Deployment"}, None),
    ],
)
def test_engine_markers_first_match_wins(path, names, engine):
    assert engine_of(Folder(path, names)) == engine


def test_stacks_infer_engine_pin_clouds_stacks_and_name():
    texts = {
        ".tool-versions": "pulumi 3.279.0\nterraform 1.9.8",
        "pulumi-sqs/Pulumi.yaml": "runtime: yaml\nresources:\n  q:\n    type: aws:sqs:Queue",
        "pulumi-sqs/Pulumi.dev.yaml": "",
        "pulumi-sqs/Pulumi.prod.yaml": "",
        "s3/main.tf": 'terraform {\n  required_version = "~> 1.6"\n}\nprovider "aws" {}',
        "gcp/net/main.tf": 'provider "google" {}',
        "README.md": None,
    }
    found = {s.path: s for s in stack_source.stacks(texts, "sld-examples")}
    sqs = found["pulumi-sqs"]
    assert (sqs.iac_type, sqs.version, sqs.runtime) == ("pulumi", "3.279.0", "yaml")
    assert sqs.pulumi_stacks == ["dev", "prod"] and sqs.suggested_name == "aws_pulumi_sqs"
    # the nearest pin wins over required_version
    assert found["s3"].version == "1.9.8" and found["s3"].clouds == ["aws"]
    assert found["gcp/net"].suggested_name == "gcp_net"
    assert set(found) == {"pulumi-sqs", "s3", "gcp/net"}


def test_required_version_when_nothing_is_pinned():
    texts = {"vpc/main.tf": 'required_version = ">= 1.5"'}
    assert stack_source.stacks(texts, "r")[0].version == ">= 1.5"


def test_pins_are_searched_upwards():
    files = {"live/.terraform-version": "1.7.5\n"}
    assert pinned("terraform", "live/dev/vpc", lambda p: files.get(p, "")) == "1.7.5"
    assert pinned("cloudformation", "live", lambda p: files.get(p, "")) == ""


@pytest.mark.parametrize(
    "pin,expected",
    [("~> 1.6", "1.10.2"), ("~> 1.6.0", "1.6.6"), (">= 1.5, < 1.8", "1.7.5"),
     ("1.6.5", "1.6.5"), ("", "1.10.2"), ("latest", "1.10.2")],
)  # fmt: skip
def test_constraints_resolve_against_releases(pin, expected):
    assert resolve(pin, ["1.10.2", "1.9.8", "1.7.5", "1.6.6", "1.5.7"]) == expected


def test_suggested_name_keeps_one_cloud_prefix():
    assert suggested_name("aws-vpc", ["aws"], "r") == "aws_vpc"
    assert suggested_name("", ["aws", "gcp"], "Infra.Repo") == "custom_infra_repo"


def test_refs_put_the_default_branch_first_and_list_tags():
    rows = [
        ("HEAD", "refs/heads/dev"),
        ("refs/heads/main", "a"),
        ("refs/heads/dev", "b"),
        ("refs/tags/v1.0.0", "c"),
    ]
    out = stack_source.refs(rows)
    assert (out.default, out.branches, out.tags) == ("dev", ["dev", "main"], ["v1.0.0"])


@pytest.mark.parametrize("ref", ["--upload-pack=touch /tmp/x", "nope", "../main"])
def test_only_an_advertised_ref_reaches_git(ref):
    known = stack_source.refs([("refs/heads/main", "a")])
    with pytest.raises(ValidationFailedError):
        stack_source.checked_ref(ref, known)


@pytest.mark.parametrize(
    "url",
    ["ssh://git@github.com/a/b.git", "git@github.com:a/b.git", "file:///etc", "ext::sh -c id",
     "/srv/repo.git", "http://github.com/a/b.git"],
)  # fmt: skip
def test_only_https_and_git_schemes_are_admitted(url):
    with pytest.raises(ValidationFailedError):
        git_remotes.admit(url, lambda provider: [])


def test_git_daemon_needs_a_trusted_host(monkeypatch):
    monkeypatch.setattr(git_remotes.settings, "GIT_TRUSTED_HOSTS", ["git-examples"])
    assert git_remotes.admit("git://git-examples/x.git", lambda p: []).protocol == "git"
    with pytest.raises(ForbiddenError):
        git_remotes.admit("git://redis:6379/x.git", lambda p: [])


def test_https_is_pinned_and_carries_the_token_only_for_its_origin(monkeypatch):
    monkeypatch.setattr(git_remotes, "public_address", lambda host, port: "140.82.121.4")
    gh = [type("I", (), {"base_url": None, "token": "gh-token"})()]
    remote = git_remotes.admit("https://github.com/acme/infra.git", lambda p: gh)
    assert remote.config["http.curloptResolve"] == "github.com:443:140.82.121.4"
    assert remote.config["http.extraHeader"].startswith("Authorization: Basic ")
    assert "gh-token" not in remote.url
    with pytest.raises(ForbiddenError):
        git_remotes.admit("https://evil.example/a/b.git", lambda p: gh)


def test_https_to_a_private_address_is_refused(monkeypatch):
    def private(host, port):
        raise git_remotes.UnsafeEndpoint("private")

    monkeypatch.setattr(git_remotes, "public_address", private)
    with pytest.raises(ForbiddenError):
        git_remotes.admit("https://github.com/acme/infra.git", lambda p: [])


@pytest.fixture
def local_repo(tmp_path):
    """A repository with an IaC folder and a symlink pointing out of it."""
    work = tmp_path / "work"
    (work / "vpc").mkdir(parents=True)
    (work / "vpc" / "main.tf").write_text('provider "aws" {}')
    os.symlink("/etc/passwd", work / "vpc" / "leak.tf")
    # Inside a git hook GIT_DIR points at the real repository: never inherit it.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    for args in (["init", "-q", "-b", "main"], ["add", "-A"],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
                 ["tag", "v1.0.0"], ["tag", "v1.0+build"]):  # fmt: skip
        subprocess.run(["git", *args], cwd=work, env=env, check=True)
    return git_cli.Remote(f"file://{work}", "file")


def test_git_reads_files_without_following_symlinks(local_repo):
    refs = stack_source.refs(git_cli.ls_remote(local_repo))
    assert (refs.default, refs.tags) == ("main", ["v1.0.0"])  # v1.0+build: not a GitRef
    for ref in ("main", "v1.0.0"):
        texts = git_cli.tree_texts(local_repo, ref, stack_source.rank)
        assert texts == {"vpc/main.tf": 'provider "aws" {}'}


def test_git_failures_never_return_stderr(local_repo):
    with pytest.raises(ValidationFailedError) as error:
        git_cli.tree_texts(local_repo, "missing", stack_source.rank)
    assert error.value.args[0] == "the repository could not be read"


@pytest.fixture
def fake_git(monkeypatch):
    calls = []
    monkeypatch.setattr(inference_routes.CACHE, "_rows", OrderedDict())
    monkeypatch.setattr(git_remotes.settings, "GIT_TRUSTED_HOSTS", ["git-examples"])

    def ls_remote(remote):
        calls.append(("ls", remote.url))
        return [("HEAD", "refs/heads/main"), ("refs/heads/main", "a"), ("refs/tags/v1", "b")]

    def tree(remote, ref, rank):
        calls.append(("tree", ref))
        return {"pulumi-sqs/Pulumi.yaml": "runtime: yaml\n  type: aws:sqs:Queue"}

    monkeypatch.setattr(git_cli, "ls_remote", ls_remote)
    monkeypatch.setattr(git_cli, "tree_texts", tree)
    return calls


REPO = "repo_url=git://git-examples/sld-examples.git"


def test_routes_answer_refs_and_stacks_and_cache_them(acme, fake_git):
    refs = acme["call"]("alice", "GET", f"/stack-source/refs?{REPO}")
    assert refs.status_code == 200, refs.text
    assert refs.json() == {"default": "main", "branches": ["main"], "tags": ["v1"]}
    out = acme["call"]("alice", "GET", f"/stack-source/stacks?{REPO}&ref=v1").json()
    assert out["stacks"][0]["suggested_name"] == "aws_pulumi_sqs"
    acme["call"]("alice", "GET", f"/stack-source/stacks?{REPO}&ref=v1")
    assert fake_git == [("ls", "git://git-examples:9418/sld-examples.git"), ("tree", "v1")]


def test_routes_refuse_unknown_refs_and_callers_without_stacks_write(acme, fake_git):
    bad = acme["call"]("alice", "GET", f"/stack-source/stacks?{REPO}&ref=nope")
    assert bad.status_code == 422
    assert acme["call"]("bob", "GET", f"/stack-source/refs?{REPO}").status_code == 403
    assert all(c[0] == "ls" for c in fake_git)


def test_versions_resolve_the_pin(acme, http):
    _, answers = http
    answers["/repos/pulumi/pulumi/releases"] = [{"tag_name": "v3.280.0"}, {"tag_name": "v3.279.0"}]
    out = acme["call"]("alice", "GET", "/stack-source/versions?iac_type=pulumi&pin=3.279.0")
    assert out.json() == {"default": "3.279.0", "versions": ["3.280.0", "3.279.0"]}
    cfn = acme["call"]("alice", "GET", "/stack-source/versions?iac_type=cloudformation").json()
    assert cfn == {"default": "", "versions": []}


def test_a_pin_the_versions_route_refuses_is_not_offered():
    texts = {".terraform-version": "latest:^1.5", "vpc/main.tf": ""}
    assert stack_source.stacks(texts, "r")[0].version == ""


@pytest.mark.parametrize(
    "url",
    ["https://github.com./acme/infra.git", "https://GitHub.com/acme/infra.git",
     "https://u:p@github.com/acme/infra.git", "https://@github.com/acme/infra.git",
     "https://github.com:99999/acme/infra.git", "https://github.com:x/acme/infra.git",
     "https://github.com/acme/infra.git?x=1", "https://github.com/acme/../infra.git"],
)  # fmt: skip
def test_urls_whose_name_could_differ_from_the_pinned_one_are_refused(url, monkeypatch):
    monkeypatch.setattr(git_remotes, "public_address", lambda host, port: "140.82.121.4")
    with pytest.raises(ValidationFailedError):
        git_remotes.admit(url, lambda p: [])


@pytest.mark.parametrize(
    "url", ["https://github.com/acme/infra.git", "https://github.com/acme/infra",
            "https://github.com/acme/infra/", "https://github.com:443/acme/infra.git",
            "https://github.com:0443/acme/infra.git"],
)  # fmt: skip
def test_git_gets_the_url_rebuilt_from_the_pinned_origin(url, monkeypatch):
    monkeypatch.setattr(git_remotes, "public_address", lambda host, port: "140.82.121.4")
    remote = git_remotes.admit(url, lambda p: [])
    assert remote.url == "https://github.com:443/acme/infra.git"
    assert remote.config["http.curloptResolve"] == "github.com:443:140.82.121.4"


class EndlessGit:
    """A git whose stdout never ends; records read sizes and kills."""

    def __init__(self, *args, **kwargs):
        self.reads, self.killed = [], False
        self.stdin, self.stdout = io.BytesIO(), self
        EndlessGit.last = self

    def read(self, size):
        self.reads.append(size)
        return b"x" * size

    def close(self):
        pass

    def kill(self):
        self.killed = True

    def wait(self):
        return -9 if self.killed else 0


def test_huge_output_is_cut_at_the_cap_and_git_killed(monkeypatch):
    monkeypatch.setattr(git_cli.subprocess, "Popen", EndlessGit)
    remote = git_cli.Remote("git://h/r.git", "git")
    out, truncated = git_cli._run(["ls-tree"], remote, "/tmp", 5, max_bytes=1_000_000)
    assert (len(out), truncated, EndlessGit.last.killed) == (1_000_000, True, True)
    assert max(EndlessGit.last.reads) <= git_cli.CHUNK


def test_an_ansible_folder_targets_its_cloud_modules_or_ssh_servers():
    texts = {
        "web/site.yml": "- hosts: all\n  tasks:\n    - apt: name=nginx",
        "buckets/site.yml": "- hosts: localhost\n  tasks:\n    - amazon.aws.s3_bucket: name=x",
    }
    found = {s.path: s for s in stack_source.stacks(texts, "ops")}
    assert found["web"].iac_type == "ansible" and found["web"].suggested_name == "vps_web"
    assert found["buckets"].clouds == ["aws"]


def test_charts_and_kustomizations_are_kubernetes_stacks_named_k8s():
    texts = {"charts/redis/Chart.yaml": None, "deploy/kustomization.yaml": None}
    found = {s.path: s for s in stack_source.stacks(texts, "ops")}
    assert (found["charts/redis"].iac_type, found["deploy"].iac_type) == ("helm", "kustomize")
    assert found["charts/redis"].clouds == ["kubernetes"]
    assert found["charts/redis"].suggested_name == "k8s_redis"
