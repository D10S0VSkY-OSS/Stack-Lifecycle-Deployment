# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One v1 provider row = one binding of an account, with the v1 column names.

The v1 repositories read and change these instead of the old provider tables; the
values are plaintext here and encrypted per field only for the worker payload, which
still decrypts them one by one with SLD_SECRET_VAULT.
"""

import datetime
from dataclasses import dataclass, field, fields, replace

from src.cloud_accounts.domain.providers import AWS, CUSTOM, spec_of
from src.cloud_accounts.infrastructure.models import CloudAccountRow
from src.cloud_accounts.infrastructure.sealing import seal, unseal
from src.shared.security.vault import encrypt

# Fields the v1 tables kept Fernet-encrypted; extra_variables were encrypted per value.
ENCRYPTED = ("access_key_id", "secret_access_key", "client_id", "client_secret")
ENCRYPTED_TEXT = ("gcloud_keyfile_json",)


@dataclass(eq=False)  # identity hash: v1 puts custom rows in a set
class LegacyRow:
    id: int
    squad: str
    environment: str
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    default_region: str | None = None
    role_arn: str | None = None
    use_irsa: bool = False
    access_key_id: str | None = None
    secret_access_key: str | None = None
    subscription_id: str | None = None
    tenant_id: str | None = None
    client_id: str | None = None
    client_secret: str | None = None
    gcloud_keyfile_json: str | None = None
    configuration: dict | None = None
    extra_variables: dict | None = None
    account: CloudAccountRow | None = field(default=None, repr=False)


_COLUMNS = {f.name for f in fields(LegacyRow)} - {"account"}


def row_of(account: CloudAccountRow, legacy_id: int, squad: str, environment: str) -> LegacyRow:
    credentials, variables = unseal(account.sealed_secret)
    spec = spec_of(account.provider)
    # Only v1 columns: a provider v1 never had (ssh) reaches the worker its own way.
    values = {n: account.settings.get(n) for n in spec.settings if n in _COLUMNS}
    values |= {n: credentials.get(n) for n in spec.credentials if n in _COLUMNS}
    if account.provider == AWS:
        values["default_region"] = account.region
        values["use_irsa"] = bool(values.get("use_irsa"))
    if account.provider == CUSTOM:
        values["configuration"] = credentials
    return LegacyRow(
        id=legacy_id,
        squad=squad,
        environment=environment,
        created_at=account.created_at,
        updated_at=account.updated_at,
        extra_variables=variables or None,
        account=account,
        **values,
    )


def write_back(row: LegacyRow, account: CloudAccountRow) -> None:
    """The account takes the row's settings, region and sealed secrets."""
    spec = spec_of(account.provider)
    settings = {n: getattr(row, n) for n in spec.settings if getattr(row, n) is not None}
    credentials = {n: getattr(row, n) for n in spec.credentials if getattr(row, n)}
    if account.provider == CUSTOM:
        credentials = dict(row.configuration or {})
    account.settings = settings
    account.region = row.default_region if account.provider == AWS else None
    account.sealed_secret = seal(credentials, dict(row.extra_variables or {}))
    account.updated_at = row.updated_at


def encrypted(row: LegacyRow) -> LegacyRow:
    """The row as the v1 table held it: what the worker payload carries."""
    values = {name: encrypt(getattr(row, name)) for name in ENCRYPTED if getattr(row, name)}
    values |= {n: encrypt(getattr(row, n)) for n in ENCRYPTED_TEXT if getattr(row, n)}
    if row.extra_variables:
        values["extra_variables"] = {k: encrypt(v) for k, v in row.extra_variables.items()}
    return replace(row, **values)


def _matches_one(row: LegacyRow, name: str, wanted) -> bool:
    if wanted is None:
        return True
    if name not in _COLUMNS or name in ENCRYPTED:
        return False  # v1 compared these with the stored ciphertext: never equal
    if name == "squad" and isinstance(wanted, list):
        return any(item in row.squad for item in wanted)
    return getattr(row, name) == wanted


def matches(row: LegacyRow, filters: dict) -> bool:
    """v1 list filters: equality, and a squad list matched as SQL LIKE '%squad%'."""
    return all(_matches_one(row, name, wanted) for name, wanted in filters.items())
