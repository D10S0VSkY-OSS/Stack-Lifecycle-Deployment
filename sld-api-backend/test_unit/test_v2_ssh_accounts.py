# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SSH (VPS) cloud accounts: pinned host key, SSRF-checked host, write-only key, and
an account no other workspace can read, check or run with."""

import base64
import logging
import uuid

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from fastapi.testclient import TestClient

from config.api import settings
from src.cloud_accounts.domain.bindings import NoCloudAccountError
from src.cloud_accounts.domain.ssh_target import pinned_host_key
from src.cloud_accounts.infrastructure.worker_credentials import resolve_account
from src.composition.api_v2 import PREFIX, build_v2
from src.shared.security.vault import decrypt
from src.shared_kernel.domain.errors import ValidationFailedError
from src.tenancy.infrastructure.v1_scope import bind_workspace
from test_unit.test_v2_cloud_accounts import FakeChecks

KEY = Ed25519PrivateKey.generate()
PRIVATE = KEY.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()
).decode()
HOST_KEY = (
    Ed25519PrivateKey.generate()
    .public_key()
    .public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
    .decode()
)
SECRETS = (PRIVATE.splitlines()[1], "s3cret-passphrase")


@pytest.fixture
def checks():
    return FakeChecks()


@pytest.fixture
def api(sqlite_sessions, make_user, checks):
    root = FastAPI()
    root.mount(PREFIX, build_v2(sqlite_sessions, checks=checks))
    return TestClient(root)


def _tenant(api, make_user, name):
    _, headers = make_user(name)
    api.post(f"{PREFIX}/workspaces", json={"name": name.title()}, headers=headers)
    base = f"{PREFIX}/workspaces/{name}"
    project = api.post(f"{base}/projects", json={"name": "web"}, headers=headers).json()
    env = api.post(f"{base}/environments", json={"name": "dev"}, headers=headers).json()
    return {"h": headers, "base": base, "project": project, "env": env}


@pytest.fixture
def acme(api, make_user):
    return _tenant(api, make_user, "acme")


def _create(api, tenant, **settings_):
    body = {
        "provider": "ssh",
        "name": "vps",
        "settings": {"host": "1.1.1.1", "user": "deploy", "host_key": HOST_KEY} | settings_,
        "credentials": {"private_key": PRIVATE, "passphrase": SECRETS[1]},
        "bindings": [{"project": tenant["project"]["slug"], "environment": tenant["env"]["id"]}],
    }
    return api.post(f"{tenant['base']}/cloud-accounts", json=body, headers=tenant["h"])


def test_the_key_is_write_only_and_the_check_gets_it_encrypted(api, acme, checks, caplog):
    caplog.set_level(logging.DEBUG)
    created = _create(api, acme, host_key=f"[vps.example.com]:2222 {HOST_KEY} root@vps")
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["settings"] == {
        "host": "1.1.1.1", "port": "22", "user": "deploy", "host_key": HOST_KEY,
    }  # fmt: skip
    assert body["credential_hints"] == {"private_key": "••••", "passphrase": "••••"}
    listed = api.get(f"{acme['base']}/cloud-accounts", headers=acme["h"])
    for text in (created.text, listed.text, caplog.text):
        assert not any(secret in text for secret in SECRETS)
    provider, payload = checks.sent[0]
    assert provider == "ssh" and PRIVATE not in str(payload)
    assert decrypt(payload["private_key"]) == PRIVATE.strip()
    assert decrypt(payload["passphrase"]) == SECRETS[1]


@pytest.mark.parametrize("host", ["127.0.0.1", "10.0.0.5", "169.254.169.254", "localhost"])
def test_private_hosts_need_the_operator_allowlist(api, acme, host, monkeypatch):
    refused = _create(api, acme, host=host)
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "SSH_HOST_NOT_ALLOWED"
    monkeypatch.setattr(settings, "SSH_HOST_ALLOWLIST", [f"{host}:22"])
    assert _create(api, acme, host=host).status_code == 201


@pytest.mark.parametrize(
    "bad",
    [
        {"host_key": ""},
        {"host_key": "ssh-dss AAAAB3NzaC1kc3MAAACBAP"},
        {"host_key": f"@cert-authority * {HOST_KEY}"},
        {"host_key": f"{HOST_KEY}\n{HOST_KEY}"},
        {"host_key": "ssh-rsa " + HOST_KEY.split()[1]},  # an ed25519 blob called rsa
        {"user": "-oProxyCommand=touch /tmp/x"},
        {"host": "-oProxyCommand=x"},
        {"port": "22 -o x"},
        {"port": "70000"},
    ],
)
def test_bad_settings_are_refused(api, acme, bad):
    refused = _create(api, acme, **bad)
    assert refused.status_code == 422, refused.text
    assert refused.json()["error"]["code"] == "SETTINGS_INVALID"


def test_a_key_is_required_and_must_look_like_one(api, acme):
    body = {"provider": "ssh", "name": "x", "settings": {"host": "1.1.1.1", "user": "u",
            "host_key": HOST_KEY}}  # fmt: skip
    path = f"{acme['base']}/cloud-accounts"
    assert api.post(path, json=body, headers=acme["h"]).json()["error"]["code"] == (
        "CREDENTIALS_REQUIRED"
    )
    body["credentials"] = {"private_key": "not a key"}
    assert api.post(path, json=body, headers=acme["h"]).json()["error"]["code"] == (
        "CREDENTIALS_INVALID"
    )


def test_fingerprints_are_pinned_as_given():
    digest = base64.b64encode(uuid.uuid4().bytes * 2).decode().rstrip("=")[:43]
    assert pinned_host_key(f"SHA256:{digest}") == f"SHA256:{digest}"
    with pytest.raises(ValidationFailedError):
        pinned_host_key(f"SHA256:{digest}x")


def test_another_workspace_cannot_use_the_account(api, make_user, acme, sqlite_db):
    account = _create(api, acme).json()
    globex = _tenant(api, make_user, "globex")
    for base in (globex["base"], acme["base"]):
        one = f"{base}/cloud-accounts/{account['id']}"
        assert api.get(one, headers=globex["h"]).status_code in (403, 404)
        assert api.post(f"{one}/checks", headers=globex["h"]).status_code in (403, 404)
    workspace = api.get(globex["base"], headers=globex["h"]).json()
    bind_workspace(sqlite_db, uuid.UUID(workspace["id"]))
    with pytest.raises(NoCloudAccountError):
        resolve_account(sqlite_db, "ssh", "web", "dev")


def test_ssh_v1_ids_come_from_their_own_sequence(engine):
    """No v1 table ever held ssh rows: create_all makes its sequence (Postgres)."""
    from sqlalchemy.orm import Session

    from src.cloud_accounts.infrastructure.sql_accounts import next_legacy_id

    if engine.dialect.name != "postgresql":
        pytest.skip("SQLite counts bindings instead (unit tests only)")
    with Session(engine) as db:
        first = next_legacy_id(db, "ssh")
        assert next_legacy_id(db, "ssh") == first + 1


def test_patterns_refuse_a_trailing_newline():
    from src.cloud_accounts.domain import ssh_target
    from src.cloud_accounts.domain.providers import checked_variables

    assert ssh_target.USER.fullmatch("deploy\n") is None
    assert ssh_target.HOSTNAME.fullmatch("vps.example.com\n") is None
    digest = "A" * 43
    assert ssh_target.FINGERPRINT.fullmatch(f"SHA256:{digest}\n") is None
    with pytest.raises(ValidationFailedError):
        checked_variables({"FOO\n": "x"})
    with pytest.raises(ValidationFailedError):
        ssh_target.checked_target({"host": "1.1.1.1", "port": "２２", "user": "u",
                                   "host_key": HOST_KEY})  # fmt: skip


def test_targets_are_hosts_or_blocks_an_admin_lists():
    from src.cloud_accounts.domain.ssh_target import checked_target
    from src.shared_kernel.domain.errors import ValidationFailedError

    base = {"host": "1.1.1.1", "user": "deploy", "host_key": "SHA256:" + "A" * 43}
    got = checked_target(base | {"targets": " app.example.com , 10.60.1.9/24 "})
    assert got["targets"] == "app.example.com,10.60.1.0/24"
    assert "targets" not in checked_target(base)
    with pytest.raises(ValidationFailedError):
        checked_target(base | {"targets": "-oProxyCommand=x"})
