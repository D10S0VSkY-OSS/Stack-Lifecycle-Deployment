# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Entra without xms_edov: a pinned tenant's member signs in only as a linked subject.

An email Entra has not verified never links or matches an account, so nobody can
claim another user's address (nOAuth). Any token the pinned tenant issued (members,
guests, members backed by a personal Microsoft account) passes the issuer check, and
then the same rule holds: unverified signs in only a subject already linked.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.composition.api_v2 import PREFIX, build_v2
from src.identity.domain.sso import SsoRefusedError
from src.identity.infrastructure.http.sso_routes import SsoWiring
from src.identity.infrastructure.oauth.providers import (
    ENTRA,
    SsoSettings,
    configured_providers,
    entra_provider,
)
from src.identity.infrastructure.sso_models import SsoIdentityRow
from src.identity.infrastructure.sso_pending import FernetPendingSeal
from src.users.application.tokens import CheckPasswd
from src.users.infrastructure.models import User
from src.users.infrastructure.repositories import hashing_passwd
from test_unit.fake_idp import FakeIdp

TID = "11111111-2222-3333-4444-555555555555"
OTHER = "99999999-2222-3333-4444-555555555555"
SEAL_KEY = b"uXAtKzXCl9zmUl7Yr7veoSIhcgSavg4k2SJb2sMdLG4="
# What Entra sends by default: an email, no email_verified and no xms_edov.
MEMBER = {"iss": f"{ENTRA}/{TID}/v2.0", "tid": TID, "email_verified": None}
VERIFIED = MEMBER | {"xms_edov": True}
GUEST = MEMBER | {"idp": f"https://sts.windows.net/{OTHER}/", "acct": 1}
MSA_TENANT = "9188040d-6c67-4c5b-b112-36a304b66dad"  # Microsoft's consumer directory
MSA_BACKED = MEMBER | {"idp": f"https://sts.windows.net/{MSA_TENANT}/"}


def _identity(tenant: str, claims: dict):
    idp = FakeIdp()
    provider = entra_provider(tenant, idp.client_id, "s", idp.transport())
    return provider.identity(idp.id_token("n", **claims), "n")


def test_a_member_without_xms_edov_passes_the_token_checks_unverified():
    identity = _identity(TID.upper(), MEMBER)
    assert (identity.provider, identity.email_verified) == ("entra", False)
    assert _identity(TID, VERIFIED).email_verified is True


@pytest.mark.parametrize("claims", [MSA_BACKED, GUEST, VERIFIED | {"idp": "live.com"}])
def test_any_token_of_the_pinned_tenant_passes_the_issuer_check(claims):
    identity = _identity(TID, claims)
    assert identity.provider == "entra"
    assert identity.email_verified is (claims.get("xms_edov") is True)


@pytest.mark.parametrize(
    ("tenant", "claims"),
    [
        ("organizations", MEMBER),  # multi-tenant without xms_edov
        ("common", MEMBER),
        (TID, MEMBER | {"email_verified": False}),
        (TID, MEMBER | {"tid": OTHER}),  # another directory
        (TID, MEMBER | {"iss": f"{ENTRA}/{OTHER}/v2.0"}),  # another issuer
        (TID, MSA_BACKED | {"iss": f"https://sts.windows.net/{TID}/"}),  # v1 issuer
    ],
)
def test_the_token_is_refused(tenant, claims):
    with pytest.raises(SsoRefusedError):
        _identity(tenant, claims)


@pytest.fixture
def idp():
    return FakeIdp()


@pytest.fixture
def client(sqlite_sessions, idp):
    settings = SsoSettings(
        web_url="http://web.test", entra_tenant_id=TID, entra_client_id=idp.client_id,
        entra_client_secret="s",
    )  # fmt: skip
    providers = configured_providers(settings, idp.transport())
    root = FastAPI()
    wiring = SsoWiring(settings, providers, FernetPendingSeal(SEAL_KEY))
    root.mount(PREFIX, build_v2(sqlite_sessions, sso=wiring))
    return TestClient(root)


def _sign_in(client, idp, claims):
    idp.claims = claims
    started = client.post(f"{PREFIX}/auth/sso/entra/start", json={"return_to": "/"}).json()
    state = idp.authorize(started["authorize_url"])
    body = {"code": "code-1", "state": state, "pending": started["pending"]}
    return client.post(f"{PREFIX}/auth/sso/entra/callback", json=body)


def _local_user(db, email="ana@example.com"):
    user = User(
        username="ana", fullname="Ana", email=email, password=hashing_passwd("Passw0rd!x"),
        role=["developer"], squad=["s1"], is_active=True,
    )  # fmt: skip
    db.add(user)
    db.commit()
    return user


def test_an_unverified_email_never_takes_over_an_existing_account(client, idp, sqlite_db):
    user = _local_user(sqlite_db)
    assert _sign_in(client, idp, MEMBER).status_code == 401
    assert sqlite_db.query(SsoIdentityRow).count() == 0
    sqlite_db.refresh(user)
    assert CheckPasswd("Passw0rd!x", user.password).verify_password()  # untouched
    assert sqlite_db.query(User).count() == 1


def test_an_unverified_brand_new_user_is_not_provisioned(client, idp, sqlite_db):
    assert _sign_in(client, idp, MEMBER).status_code == 401
    assert sqlite_db.query(User).count() == 0


def test_a_linked_subject_signs_in_without_xms_edov(client, idp, sqlite_db):
    user = _local_user(sqlite_db)
    assert _sign_in(client, idp, VERIFIED).status_code == 200  # links the subject
    assert _sign_in(client, idp, MEMBER).status_code == 200  # then the subject suffices
    [linked] = sqlite_db.query(SsoIdentityRow).all()
    assert (linked.provider, linked.user_id) == ("entra", user.id)
    assert _sign_in(client, idp, GUEST).status_code == 200  # same tenant, same subject


def test_an_msa_backed_member_signs_in_only_once_linked(client, idp, sqlite_db):
    user = _local_user(sqlite_db)
    assert _sign_in(client, idp, MSA_BACKED).status_code == 401  # unverified, unlinked
    assert sqlite_db.query(SsoIdentityRow).count() == 0
    sqlite_db.add(
        SsoIdentityRow(provider="entra", subject="google-sub-1", user_id=user.id, email="x@y")
    )
    sqlite_db.commit()
    assert _sign_in(client, idp, MSA_BACKED).status_code == 200
