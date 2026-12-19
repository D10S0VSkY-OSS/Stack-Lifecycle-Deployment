# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Stack forms: derivation from the worker's parsed variables, reconcile after a
refresh, server-side value checks and the HTTP edge."""

import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from src.stack_forms.application import forms as uc
from src.stack_forms.application.dto import FormIn, PreviewIn
from src.stack_forms.domain.form_schema import UNASSIGNED, derive, reconcile
from src.stack_forms.domain.values import check_values
from src.stack_forms.infrastructure import form_edits
from src.stack_forms.infrastructure.http import deploy_guard
from src.stack_forms.infrastructure.sql_forms import SqlStackForms
from src.stacks.infrastructure.models import Stack


def no_read(_row):  # these calls carry no output reference
    return False


# Real output of the worker's read_variables (HCL2 path) on a varied variables.tf.
VARS = json.loads((Path(__file__).parent / "fixtures/worker_variables.json").read_text())[
    "variable"
]


def test_kinds_and_widgets_from_the_worker_output():
    fields = derive(VARS)["fields"]
    got = {name: (f["kind"], f["widget"]) for name, f in fields.items()}
    assert got == {
        "region": ("string", "select"),
        "azs": ("list", "tags"),
        "enable_nat": ("bool", "toggle"),
        "count_n": ("number", "number"),
        "tags": ("map", "keyvalue"),
        "db": ("object", "group"),
        "rules": ("object_list", "rows"),
        "password": ("string", "password"),
        "nm": ("string", "text"),
        "untyped": ("string", "text"),
    }
    assert fields["region"]["options"] == ["eu-west-1", "us-east-1", "us-west-2"]
    assert fields["db"]["subfields"] == [
        {"name": "name", "kind": "string"},
        {"name": "size", "kind": "number"},
    ]
    assert fields["nm"]["pattern"] == "^[a-z]+$" and fields["nm"]["required"]


def test_hcl1_quoted_types_and_mangled_regex():
    fields = derive({
        "m": {"type": 'map("string")'},
        "b": {"type": "string", "validation": [{"condition": 'can(regex("^[a-z]{2,6", var.b))'}]},
    })["fields"]  # fmt: skip
    assert fields["m"]["kind"] == "map"
    assert fields["b"]["pattern"] is None  # `}` stripped by the worker: never enforced


def test_sensitive_defaults_never_leave_the_server():
    form = reconcile(
        {"fields": {"password": {"default": "leak", "env_defaults": {"p": "x"}}}}, VARS
    )
    assert form["fields"]["password"]["default"] is None
    assert form["fields"]["password"]["env_defaults"] == {}
    assert "s3cret" not in json.dumps(derive(VARS))


def test_reconcile_keeps_order_flags_new_and_removed():
    overlay = {
        "sections": [{"id": "net", "title": "Network", "fields": ["azs", "region", "gone"]}],
        "fields": {"region": {"label": "Region", "widget": "toggle"}, "azs": {}, "gone": {}},
    }
    form = reconcile(overlay, VARS)
    assert form["sections"][0]["fields"] == ["azs", "region", "gone"]
    assert form["sections"][-1]["id"] == UNASSIGNED
    assert "enable_nat" in form["sections"][-1]["fields"]
    assert form["fields"]["region"]["label"] == "Region"
    assert form["fields"]["region"]["widget"] == "select"  # toggle is not a string widget
    assert form["fields"]["gone"]["status"] == "removed"
    assert form["fields"]["enable_nat"]["status"] == "new"


@pytest.mark.parametrize(
    ("values", "errors"),
    [
        ({"nm": "abc", "count_n": "3", "enable_nat": True}, []),
        ({"nm": "abc", "count_n": True}, ["count_n: expected number"]),
        ({"nm": "ABC"}, ["nm: does not match ^[a-z]+$"]),
        ({"nm": "abc", "region": "mars-1"}, ["region: not one of eu-west-1, us-east-1, us-west-2"]),
        ({"nm": "abc", "azs": "a"}, ["azs: expected list"]),
        ({}, ["nm: required"]),
        ({"nm": "abc", "extra": {"any": 1}}, []),
    ],
)
def test_check_values(values, errors):
    assert check_values(derive(VARS), values, has_tfvars=False) == errors


def test_hidden_or_tfvars_fields_are_not_required():
    form = reconcile(
        {"fields": {"nm": {"visible_when": {"field": "enable_nat", "equals": True}}}}, VARS
    )
    assert check_values(form, {"enable_nat": False}, has_tfvars=False) == []
    assert check_values(derive(VARS), {}, has_tfvars=True) == []


def test_form_dto_refuses_bad_input():
    with pytest.raises(ValidationError):
        FormIn.model_validate({"sections": [], "fields": {"x": {"widget": "rocket"}}})
    with pytest.raises(ValidationError):
        FormIn.model_validate({"sections": [], "fields": {"x": {"pattern": "("}}})


def _stack(db, squads=("red",)):
    row = Stack(stack_name="aws_vpc", squad_access=list(squads), var_json={"variable": VARS})
    db.add(row)
    db.commit()
    return row


def test_sql_store_saves_the_reconciled_overlay(v1_db):
    stack = _stack(v1_db)
    store = SqlStackForms(v1_db)
    edits = {
        "sections": [{"id": "a", "title": "A", "fields": ["nm"]}],
        "fields": {"nm": {"label": "N"}},
    }
    form = uc.save_form(store, stack, edits, "alice")
    assert form["customized"] and form["fields"]["nm"]["label"] == "N"
    assert "kind" not in store.get(stack.id)["fields"]["nm"]
    assert form["fields"]["azs"]["status"] == "ok"  # saving acknowledges new variables


def test_deploy_guard_refuses_invalid_variables(v1_db):
    stack = _stack(v1_db)
    with pytest.raises(HTTPException) as refused:
        deploy_guard.checked_variables(
            v1_db, stack, {"nm": 1.5, "count_n": "x"}, "", reader=no_read
        )
    assert refused.value.status_code == 422
    assert deploy_guard.checked_variables(v1_db, stack, {"nm": "ok"}, None, reader=no_read) == {
        "nm": "ok"
    }


def test_preview_parses_without_saving(v1_db, monkeypatch):
    monkeypatch.setattr(form_edits, "resolve_git_token", lambda db, repo, squad: "")
    names = []
    monkeypatch.setattr(
        form_edits,
        "sync_git",
        lambda **kw: names.append(kw["name"]) or ("task", {"variable": VARS}),
    )
    body = PreviewIn(git_repo="https://github.com/acme/vpc.git", branch="main")
    assert form_edits.preview(v1_db, body, "*").fields["region"]["widget"] == "select"
    form_edits.preview(v1_db, body, "*")
    assert len(set(names)) == 2 and all(n.startswith("preview-") for n in names)
    with pytest.raises(ValidationError):
        PreviewIn(git_repo="https://x/$(rm -rf)", branch="main")


class MemoryForms:
    """In-memory FormStore: the use cases need nothing else."""

    def __init__(self) -> None:
        self.rows: dict[int, dict] = {}

    def get(self, stack_id: int) -> dict | None:
        return self.rows.get(stack_id)

    def save(self, stack_id: int, overlay: dict, username: str) -> None:
        self.rows[stack_id] = overlay


def test_saved_form_stores_only_edits_so_refreshes_still_show():
    store = MemoryForms()
    stack = SimpleNamespace(id=1, var_json={"variable": json.loads(json.dumps(VARS))})
    designer_body = uc.stack_form(store, stack)  # the designer sends whole fields back
    designer_body["fields"]["region"]["label"] = "Region"
    uc.save_form(store, stack, designer_body, "alice")
    assert store.rows[1]["fields"]["region"] == {"label": "Region"}
    assert store.rows[1]["fields"]["azs"] == {}
    stack.var_json["variable"]["count_n"]["default"] = 5
    assert uc.stack_form(store, stack)["fields"]["count_n"]["default"] == 5


def test_partial_put_keeps_derived_rules(v1_db):
    stack = _stack(v1_db)
    body = {"sections": [], "fields": {"region": {"label": "R"}, "nm": {"help": "lower"}}}
    form = uc.save_form(SqlStackForms(v1_db), stack, FormIn(**body).as_overlay(), "root")
    assert form["fields"]["region"]["options"] == ["eu-west-1", "us-east-1", "us-west-2"]
    assert form["fields"]["nm"]["required"] and form["fields"]["nm"]["help"] == "lower"


def test_bare_values_and_other_engines_derive():
    form = derive({"queueName": {"type": "string"}, "legacy": "eu", "empty": None})
    assert form["fields"]["legacy"]["default"] == "eu"
    assert form["fields"]["queueName"]["required"]
    assert check_values(form, {"queueName": "q", "empty": "x"}, has_tfvars=False) == []


def test_patterns_with_quantifiers_survive_and_mangled_ones_are_skipped():
    def pattern(condition):
        return derive({"x": {"type": "string", "validation": [{"condition": condition}]}})[
            "fields"
        ]["x"]["pattern"]

    assert pattern('can(regex("^[a-z]{2,8}$", var.x))') == "^[a-z]{2,8}$"
    assert pattern("can(regex(^[a-z0-9][a-z0-9.-]{2,62}$,var.x))") == "^[a-z0-9][a-z0-9.-]{2,62}$"
    assert pattern('can(regex("^[a-z]{2,8$", var.x))') is None
    form = derive(
        {"x": {"type": "string", "validation": {"condition": 'regex("^[a-z]{2,8}$", var.x)'}}}
    )
    assert check_values(form, {"x": "ab"}, False) == []
    assert check_values(form, {"x": "a"}, False) == ["x: does not match ^[a-z]{2,8}$"]


def test_legacy_description_metadata_seeds_sections():
    form = derive({
        "cidr": {"description": "A2||The VPC CIDR"},
        "name": {"description": "A1|Network|VPC name"},
        "size": {"description": 'order: B1\nvars_group: "Database"\ndescription: "Disk GB"'},
        "plain": {"description": "no metadata"},
    })  # fmt: skip
    assert [(s["title"], s["fields"]) for s in form["sections"]] == [
        ("Network", ["name", "cidr"]),
        ("Database", ["size"]),
        ("Variables", ["plain"]),
    ]
    assert form["fields"]["cidr"]["help"] == "The VPC CIDR"
    assert form["fields"]["size"]["help"] == "Disk GB"


def test_a_form_stays_in_its_workspace(v1_db, sqlite_sessions):
    import uuid

    from src.tenancy.infrastructure.models import WorkspaceRow
    from src.tenancy.infrastructure.v1_scope import bind_workspace

    stack = _stack(v1_db)
    SqlStackForms(v1_db).save(stack.id, {"fields": {}}, "alice")
    other = sqlite_sessions()
    other.add(WorkspaceRow(id=uuid.uuid4(), slug="other", name="other"))
    other.commit()
    bind_workspace(other, other.query(WorkspaceRow).filter_by(slug="other").one().id)
    assert SqlStackForms(other).get(stack.id) is None
    other.close()


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc",
        "ssh://git@github.com/acme/vpc.git",
        "https://10.0.0.1/acme/vpc.git",
        "https://intranet.example/acme/vpc.git",
    ],
)
def test_worker_never_clones_what_the_api_would_not_read(v1_db, monkeypatch, url):
    from src.shared.helpers import push_task
    from src.shared_kernel.domain.errors import DomainError

    sent = []
    monkeypatch.setattr(push_task.celery_app, "send_task", lambda *a, **k: sent.append(a))
    with pytest.raises(DomainError):
        push_task.sync_git(
            "s", url, "main", "", "default", "squad", "n", workspace_id=str(uuid.uuid4()), db=v1_db
        )
    assert not sent
