# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Step p5_09: v1 provider rows become cloud accounts with one binding each, keeping
their ids and their secrets (sealed again); a second run changes nothing."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.cloud_accounts.infrastructure import v1_accounts
from src.shared.security.vault import encrypt
from src.tenancy.infrastructure.bootstrap import tenancy_bootstrap
from src.tenancy.infrastructure.legacy_rows import default_workspace_id
from src.tenancy.infrastructure.v1_scope import bind_workspace
from test_unit.legacy_schema import legacy_user, old_schema, scalar

ROWS = {
    "aws_provider": [
        {
            "id": 7,
            "squad": "team",
            "environment": "dev",
            "access_key_id": encrypt("AKIAOLD0000000000001"),
            "secret_access_key": encrypt("old-secret"),
            "default_region": "eu-west-1",
            "use_irsa": False,
            "extra_variables": {"TF_VAR_a": encrypt("1")},
        },
        {
            "id": 9,
            "squad": "*",
            "environment": "prod",
            "use_irsa": True,
            "role_arn": "arn:aws:iam::123456789012:role/x",
            "default_region": "us-east-1",
        },
        {"id": 11, "squad": "team", "environment": "stage", "access_key_id": "not-a-token"},
    ],
    "azure_provider": [
        {
            "id": 7,
            "squad": "team",
            "environment": "dev",
            "client_id": encrypt("azure-client-id"),
            "client_secret": encrypt("azure-client-secret"),
            "subscription_id": "sub",
            "tenant_id": "ten",
        }
    ],
    "gcloud_provider": [
        {
            "id": 3,
            "squad": "team",
            "environment": "dev",
            "gcloud_keyfile_json": encrypt("{'a': 'b'}"),
        }
    ],
    "custom_provider": [
        {"id": 4, "squad": "team", "environment": "dev", "configuration": encrypt("{'K': 'v'}")}
    ],
}


def _seed(engine):
    old = old_schema(engine)
    with engine.begin() as conn:
        conn.execute(old.tables["users"].insert(), [legacy_user(1, "old", ["owner"], ["team"])])
        for table, values in ROWS.items():
            for value in values:  # one by one: the rows set different columns
                conn.execute(old.tables[table].insert().values(**value))


def _v1(engine, provider):
    with Session(engine) as db:
        bind_workspace(db, default_workspace_id(db.connection()))
        return {row.id: row for row in v1_accounts.rows(db, provider)}


def test_every_provider_row_becomes_an_account_with_its_id_and_secrets(blank):
    _seed(blank)
    tenancy_bootstrap(blank)
    aws = _v1(blank, "aws")
    assert sorted(aws) == [7, 9, 11]
    assert (aws[7].squad, aws[7].environment, aws[7].default_region) == ("team", "dev", "eu-west-1")
    assert (aws[7].access_key_id, aws[7].secret_access_key) == (
        "AKIAOLD0000000000001",
        "old-secret",
    )
    assert aws[7].extra_variables == {"TF_VAR_a": "1"}
    assert (aws[9].squad, aws[9].use_irsa, aws[9].access_key_id) == ("*", True, None)
    assert aws[9].role_arn == "arn:aws:iam::123456789012:role/x"
    assert aws[11].account.status == "no_access"  # undecryptable: moved, flagged, no secret
    assert aws[11].account.sealed_secret is None
    assert _v1(blank, "azure")[7].client_secret == "azure-client-secret"
    assert _v1(blank, "gcp")[3].gcloud_keyfile_json == "{'a': 'b'}"
    assert _v1(blank, "custom")[4].configuration == {"K": "v"}
    sealed = scalar(blank, "SELECT sealed_secret FROM cloud_accounts WHERE provider = 'azure'")
    assert "azure-client-secret" not in sealed and "azure-client-id" not in sealed


def test_second_run_changes_nothing(blank):
    _seed(blank)
    tenancy_bootstrap(blank)
    from src.cloud_accounts.infrastructure.migration import migrate_provider_tables

    with blank.begin() as conn:
        migrate_provider_tables(conn)  # even past the marker, nothing is copied twice
    assert tenancy_bootstrap(blank) == []
    assert scalar(blank, "SELECT count(*) FROM cloud_accounts") == 6
    assert scalar(blank, "SELECT count(*) FROM cloud_account_bindings") == 6
    with blank.connect() as conn:
        ids = conn.execute(text("SELECT provider, legacy_id FROM cloud_account_bindings")).all()
    assert sorted(ids) == sorted(
        [("aws", 7), ("aws", 9), ("aws", 11), ("azure", 7), ("gcp", 3), ("custom", 4)]
    )
