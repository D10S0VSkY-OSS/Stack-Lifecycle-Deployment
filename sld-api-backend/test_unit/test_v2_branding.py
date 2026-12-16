# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/workspaces/{ws}/branding: who edits, the contrast rule and the logo pipeline."""

from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from src.branding.domain.logo import MAX_BYTES
from src.identity.domain.permissions import SYSTEM_ROLES

LOGO = "/branding/logo"


def image_bytes(fmt="PNG", size=(64, 32), **save) -> bytes:
    out = BytesIO()
    Image.new("RGBA" if fmt != "JPEG" else "RGB", size, (200, 30, 60)).save(out, fmt, **save)
    return out.getvalue()


def upload(ws, who, data, name="logo.png", content_type="image/png"):
    _, headers = ws["people"][who]
    files = {"logo": (name, data, content_type)}
    return ws["client"].put(ws["base"] + LOGO, files=files, headers=headers)


@pytest.fixture
def ws(acme, v2_client):
    return acme | {"client": v2_client, "base": "/api/v2/workspaces/acme"}


def test_no_row_means_the_default_and_only_the_owner_may_edit(ws):
    owner = ws["call"]("alice", "GET", "/branding").json()
    assert owner["preset"] == "minimal" and owner["logo_url"] is None and owner["can_edit"]
    member = ws["call"]("bob", "GET", "/branding").json()
    assert member["can_edit"] is False


def test_owner_saves_and_every_member_reads_it(ws):
    body = {"preset": "corporate", "platform_name": "Acme Cloud", "primary": "#1f3d2b"}
    saved = ws["call"](
        "alice",
        "PUT",
        "/branding",
        {**body, "sidebar_top": "#14532d", "sidebar_bottom": "#052e16", "font": "serif"},
    )
    assert saved.status_code == 200, saved.text
    seen = ws["call"]("bob", "GET", "/branding").json()
    assert (seen["preset"], seen["platform_name"], seen["primary"]) == (
        "corporate",
        "Acme Cloud",
        "#1F3D2B",
    )
    assert seen["sidebar_top"] == "#14532D" and seen["font"] == "serif"


def test_member_gets_403_on_every_write(ws):
    assert ws["call"]("bob", "PUT", "/branding", {"preset": "kiboup"}).status_code == 403
    assert upload(ws, "bob", image_bytes()).status_code == 403
    assert ws["call"]("bob", "DELETE", LOGO).status_code == 403


def test_branding_write_is_owner_only_by_default_but_assignable():
    assert not any("branding:write" in role.permissions for role in SYSTEM_ROLES)


def test_a_custom_role_with_branding_write_may_edit(ws):
    role = ws["call"](
        "alice",
        "POST",
        "/roles",
        {"key": "brand", "name": "Brand", "permissions": ["branding:write"]},
    )
    assert role.status_code == 201, role.text
    ws["grant"]("bob", role.json()["id"])
    assert ws["call"]("bob", "PUT", "/branding", {"preset": "kiboup"}).status_code == 200
    assert ws["call"]("bob", "GET", "/branding").json()["can_edit"] is True


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"text": "#CCCCCC"}, "LOW_CONTRAST"),
        ({"background": "#262B40"}, "LOW_CONTRAST"),  # the preset's own text on it
        ({"sidebar_top": "#FFFFFF", "sidebar_bottom": "#000000"}, "LOW_SIDEBAR_CONTRAST"),
    ],
)
def test_unreadable_colours_are_refused(ws, body, code):
    response = ws["call"]("alice", "PUT", "/branding", body)
    assert response.status_code == 422 and response.json()["error"]["code"] == code


@pytest.mark.parametrize(
    "body",
    [
        {"primary": "red"},
        {"primary": "#12345"},
        {"font": "comic-sans"},
        {"preset": "retired"},
        {"sidebar_top": "#000000"},
        {"platform_name": "x" * 41},
        {"logo": "data:image/png;base64,AA=="},
    ],
)
def test_malformed_branding_is_422(ws, body):
    assert ws["call"]("alice", "PUT", "/branding", body).status_code == 422


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_logo_is_redrawn_without_metadata_and_served_safely(ws, fmt):
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "<script>alert(1)</script>")
    extra = {"pnginfo": info} if fmt == "PNG" else {"exif": b"Exif\x00\x00<script>"}
    raw = image_bytes(fmt, (2000, 1000), **extra)
    saved = upload(ws, "alice", raw)
    assert saved.status_code == 200, saved.text
    url = saved.json()["logo_url"]
    assert url.startswith("/api/v2/workspaces/") and "?v=" in url
    served = ws["client"].get(url, headers=ws["people"]["bob"][1])
    mime = f"image/{fmt.lower()}"
    assert served.status_code == 200 and served.headers["content-type"] == mime
    assert served.headers["x-content-type-options"] == "nosniff"
    assert served.headers["content-security-policy"] == "sandbox; default-src 'none'"
    assert "immutable" in served.headers["cache-control"]
    assert b"<script" not in served.content
    assert Image.open(BytesIO(served.content)).size == (512, 256)


def test_logo_etag_answers_304(ws):
    url = upload(ws, "alice", image_bytes()).json()["logo_url"]
    first = ws["client"].get(url, headers=ws["people"]["bob"][1])
    etag = first.headers["etag"]
    again = ws["client"].get(url, headers=ws["people"]["bob"][1] | {"If-None-Match": etag})
    assert again.status_code == 304 and again.content == b""
    unversioned = ws["client"].get(url.split("?")[0], headers=ws["people"]["bob"][1])
    assert unversioned.headers["cache-control"] == "private, no-cache"


SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


@pytest.mark.parametrize(
    ("data", "name", "content_type", "code"),
    [
        (SVG, "logo.svg", "image/svg+xml", "LOGO_TYPE"),
        (SVG, "logo.png", "image/png", "LOGO_TYPE"),  # lies about its type
        (
            image_bytes() + b"<html><script>alert(1)</script></html>",
            "x.png",
            "image/png",
            "LOGO_TYPE",
        ),  # PNG+HTML polyglot
        (image_bytes("GIF"), "logo.gif", "image/gif", "LOGO_TYPE"),
        (
            b"\x89PNG\r\n\x1a\n" + b"\0" * 20 + b"IEND\xaeB`\x82",
            "x.png",
            "image/png",
            "LOGO_UNREADABLE",
        ),
        (b"\x89PNG\r\n\x1a\n" + b"\0" * MAX_BYTES, "big.png", "image/png", "LOGO_TOO_LARGE"),
    ],
)
def test_bad_logos_are_refused(ws, data, name, content_type, code):
    response = upload(ws, "alice", data, name, content_type)
    assert response.status_code == 422 and response.json()["error"]["code"] == code
    assert ws["call"]("alice", "GET", "/branding").json()["logo_url"] is None


def test_removing_the_logo_makes_it_404(ws):
    url = upload(ws, "alice", image_bytes()).json()["logo_url"]
    assert ws["call"]("alice", "DELETE", LOGO).json()["logo_url"] is None
    assert ws["client"].get(url, headers=ws["people"]["alice"][1]).status_code == 404


def test_an_upload_over_the_request_cap_is_413(ws):
    response = upload(ws, "alice", b"\x89PNG\r\n\x1a\n" + b"\0" * (3 * 1024 * 1024))
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
