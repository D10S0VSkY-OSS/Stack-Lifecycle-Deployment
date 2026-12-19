# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""SSO against a fake provider: state, nonce, PKCE, id_token checks and account linking."""

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.composition.api_v2 import PREFIX, build_v2
from src.identity.infrastructure.http.sso_routes import SsoWiring
from src.identity.infrastructure.oauth.providers import SsoSettings, configured_providers
from src.identity.infrastructure.sso_pending import FernetPendingSeal
from src.tenancy.infrastructure.models import WorkspaceMemberRow
from src.users.application.tokens import CheckPasswd
from src.users.infrastructure.models import User
from src.users.infrastructure.repositories import hashing_passwd
from test_unit.fake_idp import FakeIdp

SEAL_KEY = b"uXAtKzXCl9zmUl7Yr7veoSIhcgSavg4k2SJb2sMdLG4="


@pytest.fixture
def idp():
    return FakeIdp()


@pytest.fixture
def client(sqlite_sessions, idp):
    settings = SsoSettings(
        web_url="http://web.test", google_client_id="client-1", google_client_secret="s",
        signup=True,
    )  # fmt: skip
    wiring = SsoWiring(
        settings, configured_providers(settings, idp.transport()), FernetPendingSeal(SEAL_KEY)
    )
    root = FastAPI()
    root.mount(PREFIX, build_v2(sqlite_sessions, sso=wiring))
    return TestClient(root)


def _start(client, return_to="/stacks"):
    response = client.post(f"{PREFIX}/auth/sso/google/start", json={"return_to": return_to})
    assert response.status_code == 200, response.text
    return response.json()


def _callback(client, state, pending, code="code-1"):
    body = {"code": code, "state": state, "pending": pending}
    return client.post(f"{PREFIX}/auth/sso/google/callback", json=body)


def _sign_in(client, idp, return_to="/stacks"):
    started = _start(client, return_to)
    return _callback(client, idp.authorize(started["authorize_url"]), started["pending"])


def test_only_configured_providers_are_listed(client):
    assert client.get(f"{PREFIX}/auth/sso/providers").json() == [
        {"name": "google", "label": "Google"}
    ]
    assert client.post(f"{PREFIX}/auth/sso/entra/start", json={}).status_code == 401


def test_first_sign_in_makes_a_pending_user_without_workspace(client, idp, sqlite_db):
    response = _sign_in(client, idp)
    assert response.status_code == 200, response.text
    assert response.json()["return_to"] == "/stacks"
    token = response.json()["access_token"]
    me = client.get(f"{PREFIX}/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["email"] == "ana@example.com"
    user = sqlite_db.query(User).filter_by(email="ana@example.com").one()
    assert user.role == ["pending"] and user.squad == []
    assert sqlite_db.query(WorkspaceMemberRow).filter_by(user_id=user.id).count() == 0
    again = _sign_in(client, idp)
    assert again.status_code == 200
    assert sqlite_db.query(User).filter_by(email="ana@example.com").count() == 1


def test_an_outside_return_path_becomes_home(client, idp):
    for unsafe in ("//evil.test", "https://evil.test", "/\\evil.test"):
        assert _sign_in(client, idp, unsafe).json()["return_to"] == "/"


def test_state_mismatch_is_refused(client, idp):
    started = _start(client)
    idp.authorize(started["authorize_url"])
    refused = _callback(client, "another-state", started["pending"])
    assert refused.status_code == 401 and refused.json()["error"]["code"] == "SSO_REFUSED"


def test_a_forged_or_foreign_pending_is_refused(client, idp):
    started = _start(client)
    state = idp.authorize(started["authorize_url"])
    assert _callback(client, state, "not-a-sealed-value").status_code == 401
    other = FernetPendingSeal(b"Q2hhbmdlZEtleUNoYW5nZWRLZXlDaGFuZ2VkS2V5MDA=")
    from src.identity.domain.sso import PendingSignIn

    forged = other.seal(PendingSignIn("google", state, "n", "v", "/"))
    assert _callback(client, state, forged).status_code == 401


def test_pkce_mismatch_is_refused(client, idp):
    first, second = _start(client), _start(client)
    idp.authorize(first["authorize_url"], code="code-a")
    challenge = idp.codes["code-a"]["challenge"]
    state = idp.authorize(second["authorize_url"], code="code-b")
    idp.codes["code-b"]["challenge"] = challenge  # the code was issued for the first flow
    assert _callback(client, state, second["pending"], code="code-b").status_code == 401


@pytest.mark.parametrize(
    "claims",
    [
        {"nonce": "replayed"},
        {"email_verified": False},
        {"email_verified": None},
        {"email": None},
        {"exp": int(time.time()) - 3600, "iat": int(time.time()) - 7200},
        {"exp": None},
        {"aud": "another-client"},
        {"iss": "https://evil.test"},
    ],
    ids=["nonce", "unverified", "no-verified-claim", "no-email", "expired", "no-exp", "aud", "iss"],
)
def test_bad_id_tokens_are_refused(client, idp, claims):
    idp.claims = claims
    assert _sign_in(client, idp).status_code == 401


def test_a_token_signed_with_another_key_is_refused(client, idp):
    from cryptography.hazmat.primitives.asymmetric import rsa

    idp.signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    assert _sign_in(client, idp).status_code == 401


def _local_user(db, email, active=True, name="ana"):
    user = User(
        username=name, fullname=name, email=email, password=hashing_passwd("Passw0rd!x"),
        role=["developer"], squad=["s1"], is_active=active,
    )  # fmt: skip
    db.add(user)
    db.commit()
    return user


def test_a_verified_email_links_the_one_existing_account(client, idp, sqlite_db):
    user = _local_user(sqlite_db, "Ana@Example.com")
    assert _sign_in(client, idp).status_code == 200
    sqlite_db.refresh(user)
    assert sqlite_db.query(User).count() == 1
    # A password set before the owner proved the email no longer opens the account.
    assert not CheckPasswd("Passw0rd!x", user.password).verify_password()
    idp.claims = {"email": "renamed@example.com"}  # same subject: same user
    assert _sign_in(client, idp).status_code == 200
    assert sqlite_db.query(User).count() == 1


def test_two_accounts_with_the_email_or_an_inactive_one_refuse(client, idp, sqlite_db):
    inactive = _local_user(sqlite_db, "ana@example.com", active=False)
    assert _sign_in(client, idp).status_code == 401
    inactive.is_active = True
    sqlite_db.commit()
    _local_user(sqlite_db, "ANA@example.com", name="ana2")
    assert _sign_in(client, idp).status_code == 401
