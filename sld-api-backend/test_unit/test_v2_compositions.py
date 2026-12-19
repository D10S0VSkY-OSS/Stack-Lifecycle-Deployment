# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Composing a stack from modules: what is refused, the Terraform it becomes, and the
commit it makes as the person. Git is a real local repository; the registry is fixed."""

import os
import subprocess
from collections import OrderedDict

import hcl2
import pytest

from src.shared_kernel.domain.errors import ValidationFailedError
from src.stacks.application import compositions
from src.stacks.domain.composition import Composition, Module, ModuleInput, render, unfilled
from src.stacks.infrastructure import git_cli, git_remotes
from src.stacks.infrastructure.http import composition_routes, routes
from src.stacks.infrastructure.registration import store

OFFICIAL = "terraform-google-modules/network/google"
REPO = "https://gitlab.com/acme/modules.git"
MONOREPO = "https://gitlab.com/acme/stacks.git"
ANSWER = {
    "version": "18.4.0",
    "description": "network",
    "root": {
        "inputs": [
            {"name": "project_id", "type": "string", "required": True},
            {"name": "labels", "type": "map(string)", "required": False},
        ],
        "outputs": [{"name": "network_id"}],
    },
    "submodules": [{"path": "modules/vpc", "inputs": [], "outputs": []}],
}


def _spec(**extra):
    modules = [
        {"id": "red", "source": OFFICIAL, "inputs": {"project_id": {"$ref": "var.project_id"}}}
    ]
    variables = [{"name": "project_id", "value": "demo"}]
    return {"name": "tienda", "cloud": "gcp", "modules": modules, "variables": variables, **extra}


NET = Module(
    OFFICIAL,
    "18.4.0",
    True,
    (ModuleInput("project_id", required=True), ModuleInput("labels")),
    ("network_id",),
)


def _render(**extra):
    return render(Composition(**_spec(**extra)), {"red": NET, "otra": NET})


def test_values_are_literals_and_references_are_not():
    evil = '${file("/etc/passwd")}"\n}\nresource "x" "y" {'
    uses = [
        {"id": "red", "source": OFFICIAL, "inputs": {"project_id": {"$ref": "var.project_id"}}},
        {"id": "otra", "source": OFFICIAL,
         "inputs": {"project_id": evil, "labels": {"a b": "%{if x}", "n": {"$ref": "module.red.network_id"}}}},
    ]  # fmt: skip
    files = _render(modules=uses, outputs=[{"name": "red", "ref": "module.red.network_id"}])
    main = hcl2.loads(files["main.tf"])
    assert set(main) == {"provider", "module"}  # no block escaped from the text
    assert "$${file(" in files["main.tf"] and "%%{if x}" in files["main.tf"]
    assert "n = module.red.network_id" in files["main.tf"]
    assert 'version = "18.4.0"' in files["main.tf"]
    assert "sensitive = true" in files["outputs.tf"]
    assert hcl2.loads(files["variables.tf"])["variable"][0]["project_id"]["default"] == "demo"


@pytest.mark.parametrize(
    "inputs,why",
    [
        ({}, "needs project_id"),
        ({"project_id": "x", "nope": 1}, "has no input nope"),
        ({"project_id": {"$ref": "var.other"}}, "no variable"),
        ({"project_id": {"$ref": "module.red.network_id"}}, "its own outputs"),
        ({"project_id": {"$ref": 'file("/x")'}}, "is not var."),
        ({"project_id": {"$ref": "var.project_id", "x": 1}}, "a reference is exactly"),
        ({"project_id": "\x08"}, "control characters"),
    ],
)
def test_what_the_module_would_not_take_is_refused(inputs, why):
    with pytest.raises(ValidationFailedError, match=why):
        _render(modules=[{"id": "red", "source": OFFICIAL, "inputs": inputs}])


def test_a_stack_without_variables_still_declares_one():
    """The worker cannot register a stack whose variables.tf is empty."""
    uses = [{"id": "red", "source": OFFICIAL, "inputs": {"project_id": "demo"}}]
    declared = hcl2.loads(_render(modules=uses, variables=[])["variables.tf"])["variable"]
    assert [list(v) for v in declared] == [["stack_name"]]


def test_an_empty_project_is_the_connected_accounts():
    files = _render(variables=[{"name": "project_id", "value": ""}])
    main = hcl2.loads(files["main.tf"])
    assert set(main) == {"data", "locals", "module"}
    assert "project_id = local.project_id" in files["main.tf"]
    assert "project_id = var.project_id\n" not in files["main.tf"]


def test_what_is_left_empty_is_asked_to_the_person():
    blank = [{"name": "project_id", "value": ""}, {"name": "bucket_name", "value": " "}]
    assert unfilled(Composition(**_spec(variables=blank))) == ["bucket_name"]
    assert unfilled(Composition(**_spec(variables=blank, cloud="custom"))) == [
        "project_id",
        "bucket_name",
    ]


def test_a_name_cannot_pick_another_clouds_account():
    with pytest.raises(ValueError, match="must not mention a cloud"):
        Composition(**_spec(name="mi_aws"))


def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    who = ["-c", "user.name=t", "-c", "user.email=t@t"]
    done = subprocess.run(["git", *who, *args], cwd=cwd, env=env, check=True, capture_output=True)
    return done.stdout.decode()


def _repo(path, files):
    path.mkdir()
    _git(path, "init", "-q", "-b", "main")
    for name, text in files.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    _git(path, "add", "-A")
    _git(path, "commit", "-qm", "x")
    return path


MODULE = 'variable "nombre" {\n  type = string\n}\noutput "id" {\n  value = var.nombre\n}\n'


@pytest.fixture
def hosts(tmp_path, monkeypatch):
    """The two repositories behind their https URLs, and a registry with one module."""
    modules = _repo(tmp_path / "modules", {
        "modules/bucket/main.tf": MODULE,
        "modules/bucket/README.md": "# Bucket\n\nGuarda ficheros.\n",
        "modules/bucket/examples/x/main.tf": MODULE,
        "modules/atado/main.tf": 'module "x" {\n  source = "../bucket"\n}\n',
    })  # fmt: skip
    stacks = _repo(tmp_path / "stacks", {"README.md": "stacks"})
    where = {REPO: modules, MONOREPO: stacks}

    def admit(url, integrations):
        return git_cli.Remote(f"file://{where[url]}", "file")

    monkeypatch.setattr(git_remotes, "admit", admit)
    monkeypatch.setattr(composition_routes.CACHE, "_rows", OrderedDict())
    monkeypatch.setattr(
        composition_routes,
        "registry",
        lambda p: ANSWER if p.startswith(f"/v1/modules/{OFFICIAL}") else None,
    )
    variables = ("task-1", {"variable": {}}, [])
    monkeypatch.setattr(
        routes, "register", lambda db, stack, user, sid: store(db, stack, user, variables, sid)
    )
    return {"modules": modules, "stacks": stacks}


def test_catalog_and_interfaces(acme, hosts):
    call = acme["call"]
    assert any(m["source"] == OFFICIAL for m in call("alice", "GET", "/module-catalog").json())
    one = call("alice", "GET", f"/module-catalog/module?source={OFFICIAL}").json()
    assert (one["version"], one["official"]) == ("18.4.0", True)
    assert [i["name"] for i in one["inputs"] if i["required"]] == ["project_id"]
    other = call("alice", "GET", "/module-catalog/module?source=evil/network/google")
    assert other.status_code == 403
    found = call("alice", "GET", f"/module-catalog/repository?repo_url={REPO}").json()
    assert [m["source"] for m in found] == [f"{REPO}//modules/atado", f"{REPO}//modules/bucket"]
    assert (
        found[1]["required_inputs"] == ["nombre"] and found[1]["description"] == "Guarda ficheros."
    )


def test_a_preview_writes_nothing_and_pins_the_version(acme, hosts):
    out = acme["call"]("alice", "POST", "/stack-compositions/previews", _spec())
    assert out.status_code == 200, out.text
    body = out.json()
    assert (body["stack_name"], body["official"]) == ("gcp_tienda", True)
    assert body["spec"]["modules"][0]["version"] == "18.4.0"
    assert _git(hosts["stacks"], "branch").split() == ["*", "main"]
    assert acme["call"]("bob", "POST", "/stack-compositions/previews", _spec()).status_code == 403


def _with_bucket(value):
    use = {"id": "caja", "source": f"{REPO}//modules/bucket", "inputs": {"nombre": value}}
    return _spec(modules=[use], cloud="custom")


def test_saving_commits_as_the_person_and_publishes_the_stack(acme, hosts):
    call, stacks = acme["call"], hosts["stacks"]
    team = call("alice", "POST", "/projects", {"name": "Team"}).json()
    body = {"spec": _with_bucket("uno"), "project": "team"}
    assert (
        call("alice", "POST", "/stack-compositions", body).json()["error"]["code"] == "NO_MONOREPO"
    )
    chosen = call("alice", "PUT", "/stack-monorepo", {"git_repo": MONOREPO})
    assert chosen.status_code == 200, chosen.text
    assert call("bob", "POST", "/stack-compositions", body).status_code == 403

    blank = {**body["spec"], "variables": [{"name": "bucket_name", "value": ""}]}
    refused = call("alice", "POST", "/stack-compositions", {**body, "spec": blank})
    assert refused.json()["error"]["code"] == "EMPTY_VARIABLES"
    assert _git(stacks, "branch").split() == ["*", "main"]  # nothing was pushed

    saved = call("alice", "POST", "/stack-compositions", body)
    assert saved.status_code == 201, saved.text
    out = saved.json()
    branch = "cloudstack/custom_tienda"
    assert out["branch"] == branch and "merge_requests" in out["review_url"]
    assert out["stack"]["project_path"] == "stacks/custom_tienda"
    assert out["stack"]["requires_admin_approval"] and out["stack"]["project_ids"] == [team["id"]]
    tree = _git(stacks, "ls-tree", "-r", "--name-only", branch).split()
    assert "README.md" in tree and "stacks/custom_tienda/modules/caja/main.tf" in tree
    assert not any("examples" in p for p in tree)
    author = _git(stacks, "log", "-1", "--format=%an <%ae>", branch).strip()
    assert author == "alice <noreply@cloudstack.invalid>"
    assert _git(stacks, "ls-tree", "-r", "--name-only", "main").split() == ["README.md"]

    # Again with a change: a second commit on the same branch, the same stack.
    again = call("alice", "POST", "/stack-compositions", {**body, "spec": _with_bucket("dos")})
    assert again.status_code == 201 and again.json()["stack"]["id"] == out["stack"]["id"]
    assert _git(stacks, "rev-list", "--count", branch).strip() == "3"
    call("alice", "POST", "/stack-compositions", {**body, "spec": _with_bucket("dos")})
    assert _git(stacks, "rev-list", "--count", branch).strip() == "3"  # nothing new, no commit

    events = call("alice", "GET", "/activity").json()["items"]
    mine = {e["username"] for e in events if "Stack custom_tienda" in e["action"]}
    assert mine == {"alice"}


def test_a_stack_of_someone_elses_repository_is_not_replaced(acme, hosts):
    call = acme["call"]
    call("alice", "POST", "/projects", {"name": "Team"})
    call("alice", "PUT", "/stack-monorepo", {"git_repo": MONOREPO})
    mine = {"name": "custom_tienda", "git_repo": "https://git.example.com/x.git"}
    assert call("alice", "POST", "/stacks", mine).status_code == 201
    out = call(
        "alice", "POST", "/stack-compositions", {"spec": _with_bucket("a"), "project": "team"}
    )
    assert out.status_code == 409
    assert _git(hosts["stacks"], "branch").split() == ["*", "main"]  # refused before writing


def test_a_module_that_needs_its_neighbours_is_refused(acme, hosts):
    spec = _spec(modules=[{"id": "x", "source": f"{REPO}//modules/atado"}])
    out = acme["call"]("alice", "POST", "/stack-compositions/previews", spec)
    assert out.status_code == 422 and "cannot travel alone" in out.text


def test_review_pages():
    page = compositions.review_url("https://github.com/a/b.git", "cloudstack/x", "main")
    assert page == "https://github.com/a/b/compare/main...cloudstack/x?expand=1"
    assert compositions.review_url("git://local/x.git", "b", "main") == ""
