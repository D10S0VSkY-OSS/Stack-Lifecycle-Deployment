# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A signed-in user links an external account: bound to the session that started it,
never into another user's account, and never down to no way to sign in."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.composition.api_v2 import PREFIX, build_v2
from src.identity.application.sso_link import start_link
from src.identity.domain.principal import Principal
from src.identity.infrastructure.http.sso_routes import SsoWiring
from src.identity.infrastructure.oauth.providers import SsoSettings, configured_providers
from src.identity.infrastructure.sql_sso_accounts import _unusable_password
from src.identity.infrastructure.sso_models import SsoIdentityRow
from src.identity.infrastructure.sso_pending import FernetPendingSeal
from src.shared_kernel.domain.errors import ForbiddenError
from test_unit.fake_idp import FakeIdp

SEAL_KEY = b"uXAtKzXCl9zmUl7Yr7veoSIhcgSavg4k2SJb2sMdLG4="
LINKS = f"{PREFIX}/me/sso-identities"


@pytest.fixture
def idp():
    return FakeIdp()


@pytest.fixture
def client(sqlite_sessions, idp):
    settings = SsoSettings(
        web_url="http://web.test", google_client_id="client-1", google_client_secret="s"
    )
    providers = configured_providers(settings, idp.transport())
    root = FastAPI()
    wiring = SsoWiring(settings, providers, FernetPendingSeal(SEAL_KEY))
    root.mount(PREFIX, build_v2(sqlite_sessions, sso=wiring))
    return TestClient(root)


def _start(client, headers):
    response = client.post(f"{LINKS}/google/start", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _finish(client, idp, started, headers, path=f"{LINKS}/google/callback"):
    state = idp.authorize(started["authorize_url"])
    body = {"code": "code-1", "state": state, "pending": started["pending"]}
    return client.post(path, json=body, headers=headers)


def _link(client, idp, headers):
    return _finish(client, idp, _start(client, headers), headers)


def test_the_link_flow_links_whatever_the_email(client, idp, sqlite_db, make_user):
    user, headers = make_user("ana")
    idp.claims = {"email": "someone@else.test", "email_verified": False}
    assert _link(client, idp, headers).status_code == 204
    [row] = sqlite_db.query(SsoIdentityRow).all()
    assert (row.provider, row.subject, row.user_id) == ("google", "google-sub-1", user.id)
    sqlite_db.refresh(user)
    assert user.password == "x"  # linking never touches the password
    listed = client.get(LINKS, headers=headers).json()
    assert listed == [{"id": row.id, "provider": "google", "email": "someone@else.test"}]
    assert _link(client, idp, headers).status_code == 204  # again: still one row
    assert sqlite_db.query(SsoIdentityRow).count() == 1


def test_a_subject_another_user_holds_is_refused(client, idp, sqlite_db, make_user):
    _, ana = make_user("ana")
    bob, bob_h = make_user("bob")
    assert _link(client, idp, ana).status_code == 204
    response = _link(client, idp, bob_h)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SSO_ALREADY_LINKED"
    assert sqlite_db.query(SsoIdentityRow).filter_by(user_id=bob.id).count() == 0


def test_a_link_intent_without_a_session_is_refused(client, idp, make_user):
    _, headers = make_user("ana")
    assert client.post(f"{LINKS}/google/start").status_code == 401
    started = _start(client, headers)
    assert _finish(client, idp, started, {}).status_code == 401


def test_a_link_started_by_another_session_is_refused(client, idp, sqlite_db, make_user):
    _, attacker = make_user("mallory")
    _, victim = make_user("ana")
    started = _start(client, attacker)  # the attacker's pending, replayed on the victim
    response = _finish(client, idp, started, victim)
    assert response.status_code == 403
    assert sqlite_db.query(SsoIdentityRow).count() == 0


def test_a_link_intent_cannot_sign_in_and_a_sign_in_cannot_link(client, idp, make_user):
    _, headers = make_user("ana")
    sign_in = f"{PREFIX}/auth/sso/google/callback"
    assert _finish(client, idp, _start(client, headers), {}, sign_in).status_code == 401
    plain = client.post(f"{PREFIX}/auth/sso/google/start", json={}).json()
    assert _finish(client, idp, plain, headers).status_code == 403


def test_an_api_key_cannot_link():
    keyed = Principal(1, "ana", "ana@example.com", via_api_key=True)
    with pytest.raises(ForbiddenError):
        start_link({}, FernetPendingSeal(SEAL_KEY), "google", "http://web.test/cb", keyed)


def test_unlinking_the_last_sign_in_method_is_refused(client, idp, sqlite_db, make_user):
    user, headers = make_user("ana")
    other = SsoIdentityRow(provider="entra", subject="e-1", user_id=user.id, email="a@b.c")
    sqlite_db.add(other)
    sqlite_db.commit()
    assert _link(client, idp, headers).status_code == 204
    google = sqlite_db.query(SsoIdentityRow).filter_by(provider="google").one()
    user.password = _unusable_password()  # an SSO-created account
    sqlite_db.commit()
    assert client.delete(f"{LINKS}/{google.id}", headers=headers).status_code == 204
    last = client.delete(f"{LINKS}/{other.id}", headers=headers)
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "LAST_SIGN_IN_METHOD"
    user.password = "x"  # with a password the last link may go
    sqlite_db.commit()
    assert client.delete(f"{LINKS}/{other.id}", headers=headers).status_code == 204


def test_nobody_unlinks_another_users_account(client, sqlite_db, make_user):
    ana, _ = make_user("ana")
    _, bob = make_user("bob")
    row = SsoIdentityRow(provider="entra", subject="e-1", user_id=ana.id, email="a@b.c")
    sqlite_db.add(row)
    sqlite_db.commit()
    assert client.delete(f"{LINKS}/{row.id}", headers=bob).status_code == 404
    assert sqlite_db.query(SsoIdentityRow).count() == 1
