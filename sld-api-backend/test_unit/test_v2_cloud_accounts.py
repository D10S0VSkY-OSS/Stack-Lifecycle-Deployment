# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/cloud-accounts: write-only credentials, bindings, checks."""

import json
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.composition.api_v2 import PREFIX, build_v2
from src.deploy.infrastructure.models import Deploy

SECRETS = ("AKIAREALLOOKING00042", "very-secret-key", "csecret-xyz", "PRIVATE-KEY-BYTES")


class FakeChecks:
    """Never a real cloud: records what would be checked and answers what it is told."""

    def __init__(self):
        self.sent, self.verdict = [], None

    def enqueue(self, provider, secreto):
        self.sent.append((provider, secreto))
        return f"task-{len(self.sent)}"

    def outcome(self, task_id):
        return self.verdict


@pytest.fixture
def checks():
    return FakeChecks()


@pytest.fixture
def owner(sqlite_sessions, make_user, checks):
    root = FastAPI()
    root.mount(PREFIX, build_v2(sqlite_sessions, checks=checks))
    client = TestClient(root)
    _, headers = make_user("alice")
    client.post(f"{PREFIX}/workspaces", json={"name": "Acme"}, headers=headers)
    base = f"{PREFIX}/workspaces/acme"
    project = client.post(f"{base}/projects", json={"name": "web"}, headers=headers).json()
    env = client.post(f"{base}/environments", json={"name": "dev"}, headers=headers).json()
    return {"c": client, "h": headers, "base": base, "project": project, "env": env}


def _call(owner, method, path, body=None):
    return owner["c"].request(method, owner["base"] + path, json=body, headers=owner["h"])


def _aws(owner, **extra):
    body = {
        "provider": "aws",
        "name": "prod",
        "region": "eu-west-1",
        "credentials": {"access_key_id": SECRETS[0], "secret_access_key": SECRETS[1]},
        "variables": {"TF_VAR_x": "1"},
        "bindings": [{"project": owner["project"]["slug"], "environment": owner["env"]["id"]}],
    } | extra
    return _call(owner, "POST", "/cloud-accounts", body)


def test_credentials_are_write_only_and_the_check_starts(owner, checks):
    created = _aws(owner)
    assert created.status_code == 201, created.text
    body = created.json()
    assert created.headers["location"].endswith(f"/cloud-accounts/{body['id']}")
    assert (body["status"], body["has_secret"]) == ("pending", True)
    assert body["credential_hints"] == {"access_key_id": "••••0042", "secret_access_key": "••••"}
    assert body["variable_names"] == ["TF_VAR_x"]
    assert body["bindings"] == [
        {
            "project_id": owner["project"]["id"],
            "all_projects": False,
            "environment_id": owner["env"]["id"],
            "legacy_id": body["bindings"][0]["legacy_id"],
        }
    ]
    listed = _call(owner, "GET", "/cloud-accounts")
    for text in (
        created.text,
        listed.text,
        _call(owner, "GET", f"/cloud-accounts/{body['id']}").text,
    ):
        assert not any(secret in text for secret in SECRETS)
    provider, payload = checks.sent[0]
    assert provider == "aws" and payload.access_key_id != SECRETS[0]  # encrypted per field


def test_a_finished_check_is_written_on_read(owner, checks):
    account = _aws(owner).json()
    checks.verdict = {"status": "ready", "reason": None}
    found = _call(owner, "GET", f"/cloud-accounts/{account['id']}").json()
    assert found["status"] == "ready" and found["checked_at"].endswith("Z")
    checks.verdict = {"status": "weird"}
    again = _call(owner, "POST", f"/cloud-accounts/{account['id']}/checks")
    assert again.status_code == 202 and again.json()["status"] == "pending"
    found = _call(owner, "GET", f"/cloud-accounts/{account['id']}").json()
    assert (found["status"], found["reason"]) == ("no_access", "check_failed")


def test_bindings_need_a_project_or_the_all_projects_opt_in(owner):
    bad = _aws(owner, bindings=[{"environment": owner["env"]["id"]}])
    assert bad.status_code == 422
    wide = _aws(owner, bindings=[{"all_projects": True}])
    assert wide.status_code == 201 and wide.json()["bindings"][0]["all_projects"] is True
    taken = _aws(owner, name="other", bindings=[{"all_projects": True}])
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "BINDING_TAKEN"


def test_put_bindings_and_in_use_accounts(owner, sqlite_db):
    account = _aws(owner).json()
    path = f"/cloud-accounts/{account['id']}"
    workspace = _call(owner, "GET", "").json()
    sqlite_db.add(
        Deploy(
            name="d",
            stack_name="aws-net",
            username="u",
            squad="web",
            environment="dev",
            workspace_id=uuid.UUID(workspace["id"]),
            project_id=uuid.UUID(owner["project"]["id"]),
            environment_id=uuid.UUID(owner["env"]["id"]),
        )
    )
    sqlite_db.commit()
    assert _call(owner, "DELETE", path).json()["error"]["code"] == "ACCOUNT_IN_USE"
    moved = _call(owner, "PUT", f"{path}/bindings", {"bindings": [{"all_projects": True}]})
    assert moved.status_code == 409
    kept = {"project": owner["project"]["id"], "environment": owner["env"]["id"]}
    both = _call(owner, "PUT", f"{path}/bindings", {"bindings": [kept, {"all_projects": True}]})
    assert both.status_code == 200 and len(both.json()["bindings"]) == 2


def test_modes_and_providers(owner, checks):
    keyless = _aws(owner, mode="keyless", credentials={}, settings={"role_arn": "arn:x"})
    assert keyless.json()["error"]["code"] == "KEYLESS_DISABLED"
    cards = {c["key"]: c for c in _call(owner, "GET", "/cloud-providers").json()}
    assert cards["aws"]["modes"] == ["credentials"] and cards["aws"]["keyless"] is None
    custom = _call(
        owner,
        "POST",
        "/cloud-accounts",
        {"provider": "custom", "name": "c", "credentials": {"API_TOKEN": "t"}},
    )
    assert custom.json()["status"] == "unchecked" and not checks.sent
    bad_name = {"provider": "custom", "name": "d", "credentials": {"bad name": "t"}}
    assert _call(owner, "POST", "/cloud-accounts", bad_name).status_code == 422
    keyfile = {"gcloud_keyfile_json": json.dumps({"type": "service_account", "x": True})}
    gcp = _call(
        owner, "POST", "/cloud-accounts", {"provider": "gcp", "name": "g", "credentials": keyfile}
    )
    assert gcp.status_code == 201 and checks.sent[-1][1].gcloud_keyfile_json
    federated = {"gcloud_keyfile_json": json.dumps({"type": "external_account", "x": True})}
    refused = {"provider": "gcp", "name": "f", "credentials": federated}
    assert _call(owner, "POST", "/cloud-accounts", refused).status_code == 422
    missing = {
        "provider": "azure",
        "name": "z",
        "settings": {"subscription_id": "s", "tenant_id": "t"},
    }
    assert _call(owner, "POST", "/cloud-accounts", missing).json()["error"]["code"] == (
        "CREDENTIALS_REQUIRED"
    )


def test_patch_replaces_only_named_credentials_and_pages_by_name(owner):
    account = _aws(owner).json()
    path = f"/cloud-accounts/{account['id']}"
    patched = _call(owner, "PATCH", path, {"credentials": {"secret_access_key": "rotated-key"}})
    assert patched.json()["credential_hints"]["access_key_id"] == "••••0042"
    assert "rotated-key" not in patched.text
    _call(owner, "POST", "/cloud-accounts", {"provider": "custom", "name": "a", "credentials": {}})
    first = _call(owner, "GET", "/cloud-accounts?limit=1").json()
    assert [a["name"] for a in first["items"]] == ["a"] and first["next_cursor"] == "a"
    rest = _call(owner, "GET", "/cloud-accounts?limit=1&cursor=a").json()
    assert [a["name"] for a in rest["items"]] == ["prod"]


def test_keyless_when_sld_signs_run_tokens(sqlite_sessions, make_user, checks, monkeypatch):
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    from src.cloud_accounts.infrastructure import worker_credentials
    from src.cloud_accounts.infrastructure.issuer import RunIssuer

    issuer = RunIssuer("https://sld.example.com/api/v2/oidc", rsa.generate_private_key(65537, 2048))
    monkeypatch.setattr(worker_credentials, "run_issuer", lambda: issuer)
    root = FastAPI()
    root.mount(PREFIX, build_v2(sqlite_sessions, checks=checks, issuer=issuer))
    client = TestClient(root)
    discovery = client.get(f"{PREFIX}/oidc/.well-known/openid-configuration")  # no credential
    assert discovery.status_code == 200 and discovery.json()["issuer"] == issuer.issuer
    keys = client.get(f"{PREFIX}/oidc/.well-known/jwks.json").json()["keys"]
    _, headers = make_user("alice")
    client.post(f"{PREFIX}/workspaces", json={"name": "Acme"}, headers=headers)
    base = f"{PREFIX}/workspaces/acme"
    cards = {c["key"]: c for c in client.get(f"{base}/cloud-providers", headers=headers).json()}
    assert cards["aws"]["modes"] == ["credentials", "keyless"]
    subject = cards["aws"]["keyless"]["subject"]
    body = {"provider": "aws", "name": "k", "mode": "keyless", "settings": {"role_arn": "arn:r"}}
    created = client.post(f"{base}/cloud-accounts", json=body, headers=headers)
    assert created.status_code == 201 and created.json()["has_secret"] is False
    token = checks.sent[-1][1]["web_identity_token"]
    public = jwt.PyJWK(keys[0]).key
    claims = jwt.decode(token, public, algorithms=["RS256"], audience="sts.amazonaws.com")
    assert (claims["iss"], claims["sub"]) == (issuer.issuer, subject)


def test_the_pod_role_needs_the_operator_and_roles_carry_the_external_id(
    owner, checks, monkeypatch
):
    irsa = {"use_irsa": True, "role_arn": "arn:aws:iam::1:role/r"}
    refused = _aws(owner, credentials={}, settings=irsa)
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "POD_ROLE_NOT_ALLOWED"
    workspace_id = _call(owner, "GET", "").json()["id"]
    monkeypatch.setenv("SLD_ALLOW_IRSA_WORKSPACES", "acme")  # slugs never count
    assert _aws(owner, credentials={}, settings=irsa).status_code == 403
    monkeypatch.setenv("SLD_ALLOW_IRSA_WORKSPACES", f"other,{workspace_id}")
    assert _aws(owner, credentials={}, settings=irsa).status_code == 201
    assert checks.sent[-1][1]["external_id"] == f"sld-{workspace_id}"
    cards = {c["key"]: c for c in _call(owner, "GET", "/cloud-providers").json()}
    assert (
        cards["aws"]["external_id"] == f"sld-{workspace_id}" and cards["gcp"]["external_id"] is None
    )


def test_reserved_variable_names_are_refused_when_saved():
    from pydantic import ValidationError

    from src.cloud_accounts.application.dto import AccountCreate, AccountUpdate

    for name in ("AWS_ENDPOINT_URL_STS", "https_proxy", "GIT_CONFIG_COUNT"):
        with pytest.raises(ValidationError, match="reserved"):
            AccountCreate(provider="aws", name="a", variables={name: "https://x.example"})
        with pytest.raises(ValidationError, match="reserved"):
            AccountUpdate(variables={name: "x"})
    assert AccountCreate(provider="aws", name="a", variables={"TF_VAR_x": "1"}).variables
