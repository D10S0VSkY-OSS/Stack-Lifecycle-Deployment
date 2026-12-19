# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The SSO profile photo: where it may come from, what it may be, and that a photo
that does not arrive never costs the sign-in. Then who may read it."""

from io import BytesIO

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from src.composition.api_v2 import PREFIX, build_v2
from src.identity.domain.sso import ProfilePhoto, SsoIdentity
from src.identity.infrastructure.http.sso_routes import SsoWiring
from src.identity.infrastructure.oauth import avatar
from src.identity.infrastructure.oauth.providers import SsoSettings, configured_providers
from src.identity.infrastructure.sql_user_avatars import SqlUserAvatars
from src.identity.infrastructure.sso_pending import FernetPendingSeal
from src.shared_kernel.domain.errors import ValidationFailedError
from test_unit.fake_idp import FakeIdp

SEAL_KEY = b"uXAtKzXCl9zmUl7Yr7veoSIhcgSavg4k2SJb2sMdLG4="
PICTURE = "https://lh3.googleusercontent.com/a/photo-id=s96-c"
NOBODY = SsoIdentity("entra", "sub", "ana@example.com")


def _png() -> bytes:
    out = BytesIO()
    Image.new("RGB", (8, 8), "red").save(out, "PNG")
    return out.getvalue()


@pytest.mark.parametrize(
    "picture",
    [
        None,
        "http://lh3.googleusercontent.com/a/x",
        "https://evil.test/a/x",
        "https://evilgoogleusercontent.com/a/x",
        "https://lh3.googleusercontent.com.evil.test/a/x",
        "https://lh3.googleusercontent.com@evil.test/a/x",
        "https://lh3.googleusercontent.com:8443/a/x",
        "https://169.254.169.254/latest/meta-data",
        "https://[::1]/a/x",
    ],
)
def test_a_google_picture_off_its_photo_host_is_never_fetched(picture):
    assert avatar.google_photo_url(picture) is None


def test_a_google_picture_is_asked_at_128_px():
    assert avatar.google_photo_url(PICTURE) == "https://lh3.googleusercontent.com/a/photo-id=s128-c"


@pytest.mark.parametrize(
    "data", [b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"<html></html>", _png() + b"<html>"]
)
def test_only_png_jpeg_or_webp_bytes_become_a_photo(data):
    with pytest.raises(ValidationFailedError):
        avatar.as_photo(data)


def test_a_png_is_redrawn_and_kept():
    assert avatar.as_photo(_png()).mime == "image/png"


def _graph(response: httpx.Response, seen: list | None = None) -> httpx.MockTransport:
    def answer(request: httpx.Request) -> httpx.Response:
        (seen if seen is not None else []).append(request)
        return response

    return httpx.MockTransport(answer)


def test_entra_reads_graph_with_the_access_token():
    seen: list[httpx.Request] = []
    photo = avatar.fetch_photo(
        "entra", NOBODY, "at-1", _graph(httpx.Response(200, content=_png()), seen)
    )
    assert photo is not None and photo.mime == "image/png"
    assert seen[0].url == avatar.GRAPH_PHOTO_URL
    assert seen[0].headers["authorization"] == "Bearer at-1"


@pytest.mark.parametrize("status", [404, 302, 500])
def test_entra_without_a_photo_answers_none(status):
    headers = {"location": "https://evil.test/x"} if status == 302 else {}
    transport = _graph(httpx.Response(status, headers=headers))
    assert avatar.fetch_photo("entra", NOBODY, "at-1", transport) is None


def test_a_body_past_the_cap_is_refused():
    big = httpx.Response(200, content=b"\xff\xd8\xff" + b"0" * avatar.MAX_PHOTO_BYTES)
    with pytest.raises(avatar.PhotoTooLargeError):
        avatar.fetch_photo("entra", NOBODY, "at-1", _graph(big))


# Sign-in end to end, against the fake Google.


@pytest.fixture
def idp():
    found = FakeIdp()
    found.claims = {"picture": PICTURE}
    return found


@pytest.fixture
def client(sqlite_sessions, idp):
    settings = SsoSettings(
        web_url="http://web.test", google_client_id="client-1", google_client_secret="s",
        signup=True,
    )  # fmt: skip
    providers = configured_providers(settings, idp.transport())
    root = FastAPI()
    sso = SsoWiring(settings, providers, FernetPendingSeal(SEAL_KEY))
    root.mount(PREFIX, build_v2(sqlite_sessions, sso=sso))
    return TestClient(root)


def _sign_in(client, idp) -> dict:
    started = client.post(f"{PREFIX}/auth/sso/google/start", json={}).json()
    body = {
        "code": "code-1",
        "state": idp.authorize(started["authorize_url"]),
        "pending": started["pending"],
    }
    response = client.post(f"{PREFIX}/auth/sso/google/callback", json=body)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_sign_in_keeps_the_google_photo(client, idp):
    idp.photo = httpx.Response(200, content=_png())
    response = client.get(f"{PREFIX}/me/avatar", headers=_sign_in(client, idp))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, max-age=3600"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert str(idp.photo_requests[0].url).endswith("=s128-c")


@pytest.mark.parametrize(
    "photo",
    [
        httpx.Response(500),
        httpx.Response(200, content=b"<svg/>"),
        httpx.Response(200, content=b"\x89PNG" + b"0" * avatar.MAX_PHOTO_BYTES),
    ],
)
def test_a_photo_that_fails_never_costs_the_sign_in(client, idp, photo):
    idp.photo = photo
    assert client.get(f"{PREFIX}/me/avatar", headers=_sign_in(client, idp)).status_code == 404


def test_a_failed_fetch_keeps_the_last_photo(client, idp):
    idp.photo = httpx.Response(200, content=_png())
    _sign_in(client, idp)
    idp.photo = httpx.Response(404)
    assert client.get(f"{PREFIX}/me/avatar", headers=_sign_in(client, idp)).status_code == 200


# Another member's photo.


def test_a_co_member_photo_needs_the_workspace(acme, sqlite_db, make_user):
    store, photo = SqlUserAvatars(sqlite_db), ProfilePhoto("image/png", _png())
    outsider, _ = make_user("dave")
    for user in (acme["people"]["bob"][0], acme["people"]["alice"][0], outsider):
        store.save(user.id, photo)
    call = acme["call"]
    assert call("alice", "GET", "/avatars/bob").status_code == 200
    assert call("alice", "GET", "/avatars/dave").status_code == 404
    assert call("alice", "GET", "/avatars/nobody").status_code == 404
    # bob is a member without any role yet: members:read nowhere.
    assert call("bob", "GET", "/avatars/alice").status_code == 403
    acme["grant"]("bob", "viewer")
    assert call("bob", "GET", "/avatars/alice").status_code == 200


def test_only_entra_asks_for_user_read():
    settings = SsoSettings(
        web_url="http://web.test", google_client_id="g", google_client_secret="s",
        entra_tenant_id="common", entra_client_id="e", entra_client_secret="s",
    )  # fmt: skip
    providers = configured_providers(settings)
    assert providers["entra"].scope == "openid profile email User.Read"
    assert providers["google"].scope == "openid profile email"
