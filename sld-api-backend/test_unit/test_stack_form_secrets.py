# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Sensitive deploy variables: masked on every read, kept on unchanged writes."""

import datetime as dt
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.deploy.infrastructure.models import Deploy
from src.stack_forms.application.dto import FormIn
from src.stack_forms.domain.secrets import (
    PLACEHOLDER,
    mask,
    mask_defaults,
    restore,
    sensitive_names,
)
from src.stack_forms.infrastructure.form_edits import check_form
from src.stack_forms.infrastructure.http import deploy_guard
from src.stack_forms.infrastructure.models import StackFormRow as SqlForm
from src.stacks.infrastructure.models import Stack


def no_read(_row):  # these calls carry no output reference
    return False


VAR_JSON = {
    "variable": {
        "password": {"type": "string", "sensitive": True, "default": "s3cret"},
        "region": {"type": "string", "default": "eu-west-1"},
    }
}
NOW = dt.datetime(2026, 12, 7)
ADMIN = SimpleNamespace(id=1, username="root", squad=["red"], role=["owner"])


def test_mask_restore_round_trip():
    names = frozenset({"password"})
    shown = mask({"password": "hunter2", "region": "eu", "blank": ""}, names | {"blank"})
    assert shown == {"password": PLACEHOLDER, "region": "eu", "blank": ""}
    assert restore(shown, {"password": "hunter2"}) == {
        "password": "hunter2",
        "region": "eu",
        "blank": "",
    }
    assert restore({"password": PLACEHOLDER}, None) == {}  # nothing stored: stack default
    declared = mask_defaults(VAR_JSON["variable"], names)
    assert declared["password"]["default"] == PLACEHOLDER
    assert VAR_JSON["variable"]["password"]["default"] == "s3cret"  # never mutated


def _seed(db):
    db.add(Stack(stack_name="aws_db", squad_access=["red"], var_json=VAR_JSON))
    row = Deploy(
        name="d1", stack_name="aws_db", squad="red", environment="dev",
        variables={"password": "hunter2", "region": "eu-west-1"}, username="u", user_id=1,
    )  # fmt: skip
    db.add(row)
    db.commit()
    return row


def test_deploy_reads_never_return_the_secret(v1_db):
    row = _seed(v1_db)
    assert row.variables["password"] == "hunter2"  # the ORM row is untouched
    only = deploy_guard.masked_variables(v1_db, row.stack_name, row.variables)
    assert only == {"password": PLACEHOLDER, "region": "eu-west-1"}
    declared = mask_defaults(VAR_JSON["variable"], sensitive_names(VAR_JSON))
    assert declared["password"]["default"] == PLACEHOLDER


def test_unchanged_placeholder_keeps_the_stored_secret(v1_db, monkeypatch):
    monkeypatch.setattr(deploy_guard.crud_users, "is_master", lambda db, user: False)
    row = _seed(v1_db)
    stack = v1_db.query(Stack).first()
    sent = {"password": PLACEHOLDER, "region": "eu-west-1"}
    assert (
        deploy_guard.checked_variables(v1_db, stack, sent, "", row.variables, reader=no_read)[
            "password"
        ]
        == "hunter2"
    )
    source = deploy_guard.source_variables(v1_db, ADMIN, row.id, "aws_db")
    assert source["password"] == "hunter2"
    outsider = SimpleNamespace(id=2, username="b", squad=["blue"], role=[])
    assert deploy_guard.source_variables(v1_db, outsider, row.id, "aws_db") is None
    assert deploy_guard.source_variables(v1_db, ADMIN, row.id, "aws_other") is None


def test_form_rules_cannot_probe_a_stored_secret(v1_db):
    """Oracle guard: no pattern/options on sensitive fields, none applied to kept secrets."""
    from src.stack_forms.domain.form_schema import reconcile
    from src.stack_forms.domain.values import check_values

    probe = {"fields": {"password": {"pattern": "^h.*", "options": ["hunter2"]}}}
    field = reconcile(probe, VAR_JSON["variable"])["fields"]["password"]
    assert field["pattern"] is None and field["options"] == []

    row = _seed(v1_db)
    stack = v1_db.query(Stack).first()
    v1_db.add(SqlForm(stack_id=stack.id, overlay=probe, updated_by="x", updated_at=NOW))
    v1_db.commit()
    sent = {"password": PLACEHOLDER, "region": "eu-west-1"}
    kept = deploy_guard.checked_variables(v1_db, stack, sent, "", row.variables, reader=no_read)
    assert kept["password"] == "hunter2"
    form = {"fields": {"password": {"kind": "string", "pattern": "^x$", "options": []}}}
    assert check_values(form, {"password": "hunter2"}, False, frozenset({"password"})) == []
    errors = check_values(form, {"password": "hunter2"}, False)
    assert errors and not any("hunter2" in e for e in errors)

    with pytest.raises(HTTPException) as refused:  # the check the form PUT runs
        check_form(stack, FormIn(sections=[], **probe))
    assert refused.value.status_code == 422 and "hunter2" not in str(refused.value.detail)


def test_conditions_cannot_depend_on_a_secret(v1_db):
    from src.stack_forms.domain.form_schema import reconcile
    from src.stack_forms.domain.values import check_values

    watch = {"fields": {"region": {"visible_when": {"field": "password", "equals": "hunter2"}}}}
    assert reconcile(watch, VAR_JSON["variable"])["fields"]["region"]["visible_when"] is None
    form = {
        "fields": {
            "password": {"kind": "string", "sensitive": True},
            "zone": {"kind": "string", "required": True, "visible_when": {"field": "password", "equals": "hunter2"}},
        }
    }  # fmt: skip
    # Same answer whatever the secret is: the condition never sees it.
    for secret in ("hunter2", "other"):
        assert check_values(form, {"password": secret}, False) == []

    stack = _seed(v1_db) and v1_db.query(Stack).first()
    with pytest.raises(HTTPException) as refused:
        check_form(stack, FormIn(sections=[], **watch))
    assert refused.value.status_code == 422 and "hunter2" not in str(refused.value.detail)
