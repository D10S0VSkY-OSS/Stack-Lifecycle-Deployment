# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/api/v2/platform roles and settings, and PUT /me/password."""

import bcrypt
import pytest

from src.composition.api_v2 import PREFIX
from src.identity.infrastructure.login_throttle import LoginThrottle
from src.users.infrastructure.models import User
from test_unit.test_v2_platform import PLATFORM, STRONG, platform  # noqa: F401 (fixture)

OLD = "0ld-Passw0rd!"


def test_role_catalogue_keeps_system_roles_read_only(v2_client, platform):  # noqa: F811
    admin = platform["admin"]
    roles = v2_client.get(f"{PLATFORM}/roles", headers=admin).json()["items"]
    builtin = next(r for r in roles if r["key"] == "developer")
    assert builtin["builtin"] is True
    patch = v2_client.patch(f"{PLATFORM}/roles/{builtin['id']}", json={"label": "x"}, headers=admin)
    assert patch.status_code == 409 and patch.json()["error"]["code"] == "ROLE_BUILTIN"
    assert v2_client.delete(f"{PLATFORM}/roles/{builtin['id']}", headers=admin).status_code == 409
    caps = v2_client.get(f"{PLATFORM}/role-capabilities", headers=admin).json()["capabilities"]
    assert "read" in caps


@pytest.mark.parametrize(
    ("key", "status"), [("owner", 409), ("pending", 409), ("v1-shadow", 422), ("a", 422)]
)
def test_reserved_and_malformed_role_keys_are_refused(v2_client, platform, key, status):  # noqa: F811
    body = {"key": key, "label": "L"}
    answer = v2_client.post(f"{PLATFORM}/roles", json=body, headers=platform["admin"])
    assert answer.status_code == status, answer.text


def test_custom_role_lifecycle(v2_client, platform):  # noqa: F811
    admin = platform["admin"]
    body = {"key": "release", "label": "Release", "capabilities": ["read"]}
    created = v2_client.post(f"{PLATFORM}/roles", json=body, headers=admin)
    assert created.status_code == 201 and created.headers["location"]
    role_id = created.json()["id"]
    bad = v2_client.patch(
        f"{PLATFORM}/roles/{role_id}", json={"capabilities": ["fly"]}, headers=admin
    )
    assert bad.status_code == 422
    good = v2_client.patch(f"{PLATFORM}/roles/{role_id}", json={"label": "Rel"}, headers=admin)
    assert good.json()["label"] == "Rel"
    assert v2_client.delete(f"{PLATFORM}/roles/{role_id}", headers=admin).status_code == 204
    assert v2_client.get(f"{PLATFORM}/roles/{role_id}", headers=admin).status_code == 404


def test_settings_mask_secrets_and_refuse_unknown_keys(v2_client, platform):  # noqa: F811
    admin = platform["admin"]
    items = v2_client.get(f"{PLATFORM}/settings", headers=admin).json()["items"]
    secret = next(i for i in items if i["secret"])
    put = {"values": {secret["key"]: "s3cret-value"}}
    assert v2_client.put(f"{PLATFORM}/settings", json=put, headers=admin).status_code == 200
    again = v2_client.get(f"{PLATFORM}/settings", headers=admin).json()["items"]
    shown = next(i for i in again if i["key"] == secret["key"])
    assert shown["value"] == "***" and shown["has_value"] is True
    kept = v2_client.put(
        f"{PLATFORM}/settings", json={"values": {secret["key"]: "***"}}, headers=admin
    )
    assert kept.json()["updated"] == []
    unknown = v2_client.put(f"{PLATFORM}/settings", json={"values": {"NOPE": "1"}}, headers=admin)
    assert unknown.status_code == 422


@pytest.fixture
def with_password(sqlite_db, platform, v2_client):  # noqa: F811
    v2_app = next(r.app for r in v2_client.app.routes if getattr(r, "path", "") == PREFIX)
    v2_app.state.login_throttle = LoginThrottle()  # in memory: no Redis in unit tests
    dev = sqlite_db.get(User, int(platform["ids"]["user_id"]))
    dev.password = bcrypt.hashpw(OLD.encode(), bcrypt.gensalt(4)).decode()
    sqlite_db.commit()
    return platform["callers"]["member_of_default"]


def test_own_password_needs_the_current_one(v2_client, with_password, sqlite_db):
    url = f"{PREFIX}/me/password"
    wrong = v2_client.put(
        url, json={"current_password": "nope", "new_password": STRONG}, headers=with_password
    )
    assert wrong.status_code == 403 and wrong.json()["error"]["code"] == "WRONG_PASSWORD"
    weak = v2_client.put(
        url, json={"current_password": OLD, "new_password": "weak"}, headers=with_password
    )
    assert weak.status_code == 422
    ok = v2_client.put(
        url, json={"current_password": OLD, "new_password": STRONG}, headers=with_password
    )
    assert ok.status_code == 204
    sqlite_db.expire_all()
    assert bcrypt.checkpw(
        STRONG.encode(), sqlite_db.query(User).filter_by(username="dev").one().password.encode()
    )


def test_own_password_guesses_are_throttled(v2_client, with_password):
    url, body = f"{PREFIX}/me/password", {"current_password": "nope", "new_password": STRONG}
    codes = [v2_client.put(url, json=body, headers=with_password).status_code for _ in range(12)]
    assert codes[:10] == [403] * 10 and codes[-1] == 429


def test_an_api_key_cannot_change_a_password(v2_client, platform):  # noqa: F811
    body = {"current_password": OLD, "new_password": STRONG}
    key = platform["callers"]["admin_api_key"]
    answer = v2_client.put(f"{PREFIX}/me/password", json=body, headers=key)
    assert answer.status_code == 403
