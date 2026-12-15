# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Every /api/v2 operation is documented for MCP and closed unless declared public."""

import pytest
from sqlalchemy.exc import OperationalError

from src.composition.api_v2 import PREFIX, PUBLIC_V2
from src.composition.openapi import LOCATED
from src.shared_kernel.infrastructure.http import ErrorOut

METHODS = {"get", "post", "put", "patch", "delete"}


def operations(client):
    paths = client.get(f"{PREFIX}/openapi.json").json()["paths"]
    return (
        (path, method, op)
        for path, item in paths.items()
        for method, op in item.items()
        if method in METHODS
    )


def test_every_operation_is_documented(v2_client):
    ids = []
    for path, method, op in operations(v2_client):
        where = f"{method.upper()} {path}"
        assert op.get("operationId") and op.get("summary") and op.get("tags"), where
        ok = next(code for code in op["responses"] if code.startswith("2"))
        if ok != "204":
            assert "content" in op["responses"][ok], f"{where} has no response model"
        ids.append(op["operationId"])
    assert len(ids) == len(set(ids)), "operation ids must be unique"


def test_the_document_says_who_publishes_it(v2_client):
    document = v2_client.get(f"{PREFIX}/openapi.json").json()
    info = document["info"]
    assert info["title"] and info["version"] and info["description"]
    assert info["license"]["identifier"] == "Apache-2.0"
    assert info["contact"]["url"].startswith("https://github.com/")
    assert "email" not in info["contact"]
    described = {tag["name"] for tag in document["tags"] if tag["description"]}
    assert described == {tag for *_, op in operations(v2_client) for tag in op["tags"]}


def test_operations_document_credentials_errors_and_parameters(v2_client):
    error = {"schema": {"$ref": "#/components/schemas/ErrorOut"}}
    for path, method, op in operations(v2_client):
        where = f"{method.upper()} {path}"
        public = PUBLIC_V2.allows(method, path)
        assert op.get("security") == (None if public else [{"ApiKeyOrBearer": []}]), where
        assert public or {"401", "503"} <= op["responses"].keys(), where
        for status, response in op["responses"].items():
            if status >= "400":
                assert response["content"]["application/json"] == error, (where, status)
        for parameter in op.get("parameters", []):
            assert parameter.get("description"), (where, parameter["name"])


def test_an_invalid_request_answers_the_documented_error(v2_client):
    response = v2_client.post(f"{PREFIX}/auth/token", json={})
    assert response.status_code == 422
    body = ErrorOut.model_validate(response.json())
    assert body.error.code == "INVALID_REQUEST" and body.error.fields


def test_located_operations_exist_and_document_the_header(v2_client):
    located = {
        op["operationId"]
        for *_, op in operations(v2_client)
        for status in ("201", "202")
        if "Location" in op["responses"].get(status, {}).get("headers", {})
    }
    assert located == LOCATED


def test_every_private_operation_rejects_anonymous_calls(v2_client):
    for path, method, _ in operations(v2_client):
        if PUBLIC_V2.allows(method, path):
            continue
        concrete = path.replace("{", "").replace("}", "")
        response = v2_client.request(method.upper(), PREFIX + concrete)
        assert response.status_code == 401, (method, path, response.status_code)
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_every_public_route_has_a_reason():
    assert all(route.reason.strip() for route in PUBLIC_V2.routes)


@pytest.mark.parametrize("header", ["Bearer nope", "Bearer sld_unknown", "Basic abc", ""])
def test_bad_credentials_are_rejected_with_the_envelope(v2_client, header):
    response = v2_client.get(f"{PREFIX}/no-such-route", headers={"Authorization": header})
    assert response.status_code == 401
    body = response.json()
    assert body["detail"] == body["error"]["message"] and body["error"]["request_id"]


def test_inactive_user_is_rejected(v2_client, make_user):
    _, headers = make_user("gone", active=False)
    assert v2_client.get(f"{PREFIX}/no-such-route", headers=headers).status_code == 401


def test_database_down_fails_closed(make_user):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.composition.api_v2 import build_v2

    def broken():
        raise OperationalError("SELECT 1", {}, Exception("down"))

    root = FastAPI()
    root.mount(PREFIX, build_v2(broken))
    _, headers = make_user("u1")
    response = TestClient(root).get(f"{PREFIX}/no-such-route", headers=headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "UNAVAILABLE"


def test_health_is_public(v2_client):
    assert v2_client.get(f"{PREFIX}/health").json() == {"status": "ok"}
