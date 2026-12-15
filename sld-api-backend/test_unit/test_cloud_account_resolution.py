# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Which account a deployment gets: the most specific binding wins, none is a 409, and
the worker payload keeps the v1 shape (each secret encrypted on its own)."""

import ast
import asyncio
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from src.cloud_accounts.domain.bindings import NoCloudAccountError, pick
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.sealing import seal
from src.cloud_accounts.infrastructure.sql_accounts import SqlCloudAccounts
from src.shared.helpers.get_data import check_prefix
from src.shared.security.vault import decrypt
from src.shared_kernel.domain.errors import ForbiddenError
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.models import WorkspacePinRow, WorkspaceRow
from src.tenancy.infrastructure.v1_scope import current_workspace
from test_unit.cloud_seed import seed_account

P, E, OTHER = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def _b(name, project, environment):
    every = project == "all"
    return SimpleNamespace(
        name=name,
        project_id=None if every else project,
        environment_id=environment,
        all_projects=every,
    )


@pytest.mark.parametrize(
    "available,expected",
    [
        (["exact", "project", "environment", "any"], "exact"),
        (["project", "environment", "any"], "project"),
        (["environment", "any"], "environment"),
        (["any"], "any"),
    ],
)
def test_the_most_specific_binding_wins(available, expected):
    scopes = {
        "exact": (P, E),
        "project": (P, None),
        "environment": ("all", E),
        "any": ("all", None),
    }
    others = [_b("other", OTHER, E), _b("other-env", P, OTHER)]
    bindings = [_b(n, *scopes[n]) for n in available] + others
    assert pick(bindings, P, E).name == expected


def test_no_covering_binding_is_refused():
    with pytest.raises(NoCloudAccountError):
        pick([_b("other", OTHER, E)], P, E)


def test_a_squad_star_binding_is_not_a_wildcard():
    """v1 matched squad "*" literally: it serves squad "*" deployments, nobody else."""
    star = _b("star", None, E)
    assert pick([star], None, E).name == "star"
    with pytest.raises(NoCloudAccountError):
        pick([star], P, E)


def _account(db, name, provider="aws", **credentials):
    row = CloudAccountRow(
        provider=provider,
        name=name,
        mode="credentials",
        region="eu-west-1",
        settings={},
        sealed_secret=seal({"secret_access_key": "s"} | credentials, {}),
        status="ready",
    )
    return SqlCloudAccounts(db, current_workspace(db)).add(row)


def _secret(db, squad="team", environment="dev", stack="aws-vpc"):
    return asyncio.run(check_prefix(db, stack, environment, squad))


def test_a_deployment_takes_its_exact_binding_over_a_workspace_wide_one(v1_db):
    seed_account(v1_db, current_workspace(v1_db), "aws", "team", "dev", access_key_id="EXACT")
    wide = _account(v1_db, "wide", access_key_id="WIDE")
    SqlCloudAccounts(v1_db, current_workspace(v1_db)).bind(wide, (None, None, True))
    v1_db.commit()
    assert decrypt(_secret(v1_db).access_key_id) == "EXACT"
    assert decrypt(_secret(v1_db, squad="other").access_key_id) == "WIDE"


def test_a_project_binding_covers_every_environment_of_it(v1_db):
    workspace_id = current_workspace(v1_db)
    project_id = legacy_rows.ensure_project(v1_db.connection(), workspace_id, "team")
    account = _account(v1_db, "team-any", access_key_id="TEAM")
    SqlCloudAccounts(v1_db, workspace_id).bind(account, (project_id, None, False))
    v1_db.commit()
    assert decrypt(_secret(v1_db, environment="prod").access_key_id) == "TEAM"
    with pytest.raises(HTTPException) as refused:
        _secret(v1_db, squad="nobody")
    assert refused.value.status_code == 409
    assert "NO_CLOUD_ACCOUNT" in refused.value.detail


def test_payloads_keep_the_v1_shape(v1_db, monkeypatch):
    workspace_id = current_workspace(v1_db)
    monkeypatch.setenv("SLD_ALLOW_IRSA_WORKSPACES", str(workspace_id))
    seed_account(v1_db, workspace_id, "gcp", "team", "dev", gcloud_keyfile_json="{'a': 'b'}")
    seed_account(v1_db, workspace_id, "custom", "team", "dev", configuration={"TOKEN": "x"})
    seed_account(
        v1_db, workspace_id, "aws", "team", "dev", use_irsa=True, role_arn="arn:aws:iam::1:role/r"
    )
    gcp = _secret(v1_db, stack="gcp-net")
    assert ast.literal_eval(decrypt(gcp.gcloud_keyfile_json)) == {"a": "b"}
    custom = _secret(v1_db, stack="custom-x")
    assert ast.literal_eval(custom["custom_provider_keyfile_json"]) == {"TOKEN": "x"}
    aws = _secret(v1_db)
    assert (aws["access_key_id"], aws["use_irsa"], aws["role_arn"]) == (
        None,
        True,
        "arn:aws:iam::1:role/r",
    )
    assert aws["external_id"] == f"sld-{workspace_id}"


def _pin(db, workspace_id, pinned: bool):
    """default is the pinned id; the slug alone gives nothing (tested below)."""
    db.query(WorkspaceRow).filter_by(id=workspace_id).update({"slug": "default"})
    db.query(WorkspacePinRow).delete()
    if pinned:
        db.add(WorkspacePinRow(name="default", workspace_id=workspace_id))
    db.commit()


def test_the_pod_role_is_only_for_listed_workspaces_and_default(v1_db, monkeypatch):
    from src.cloud_accounts.infrastructure.models import CloudAccountRow

    workspace_id = current_workspace(v1_db)
    with pytest.raises(ForbiddenError):  # v1 cannot create one outside default either
        seed_account(v1_db, workspace_id, "aws", "team", "dev", use_irsa=True, role_arn="arn:r")
    v1_db.rollback()
    _pin(v1_db, workspace_id, pinned=True)
    seed_account(v1_db, workspace_id, "aws", "team", "dev", use_irsa=True, role_arn="arn:r")
    assert _secret(v1_db)["use_irsa"] is True  # migrated v1 IRSA keeps working in default
    _pin(v1_db, workspace_id, pinned=False)  # named "default", but not the pinned one
    with pytest.raises(HTTPException, match="pod role"):
        _secret(v1_db)
    assert v1_db.query(CloudAccountRow).count() == 1


def test_a_squad_without_account_never_gets_another_squads_credentials(v1_db):
    workspace_id = current_workspace(v1_db)
    seed_account(v1_db, workspace_id, "aws", "team", "dev", access_key_id="TEAM")
    seed_account(v1_db, workspace_id, "aws", "*", "dev", access_key_id="STAR")  # as migrated
    assert decrypt(_secret(v1_db, squad="*").access_key_id) == "STAR"
    for squad in ("other", "brand-new"):
        with pytest.raises(HTTPException) as refused:
            _secret(v1_db, squad=squad)
        assert refused.value.status_code == 409
    legacy_rows.ensure_project(v1_db.connection(), workspace_id, "known-no-account")
    with pytest.raises(HTTPException):
        _secret(v1_db, squad="known-no-account")


def test_an_aws_account_without_keys_is_the_pod_role_too(v1_db, monkeypatch):
    """No keys and no use_irsa would still run on the worker's own identity."""
    workspace_id = current_workspace(v1_db)
    no_keys = {"access_key_id": None, "secret_access_key": None}
    with pytest.raises(ForbiddenError):
        seed_account(v1_db, workspace_id, "aws", "team", "dev", **no_keys)
    v1_db.rollback()
    _pin(v1_db, workspace_id, pinned=True)
    seed_account(v1_db, workspace_id, "aws", "team", "dev", **no_keys)  # as migrated
    _pin(v1_db, workspace_id, pinned=False)
    with pytest.raises(HTTPException, match="pod role"):
        _secret(v1_db)
    monkeypatch.setenv("SLD_ALLOW_IRSA_WORKSPACES", str(workspace_id))
    assert _secret(v1_db).access_key_id is None
