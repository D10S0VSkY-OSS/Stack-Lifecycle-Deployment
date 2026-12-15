# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A job's token opens its own state key only; the API's shared token opens any."""

import base64
import importlib
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
KEY = "k" * 32


@pytest.fixture
def main(monkeypatch, tmp_path):
    monkeypatch.setenv("SLD_REMOTE_STATE_TOKEN", "shared")
    monkeypatch.setenv("SLD_STATE_TOKEN_KEY", KEY)
    monkeypatch.setenv("SLD_STORAGE_BACKEND", "local")
    monkeypatch.chdir(tmp_path)
    sys.modules.pop("main", None)
    return importlib.import_module("main")


def _basic(password: str) -> str:
    return "Basic " + base64.b64encode(f"sld:{password}".encode()).decode()


def test_a_job_token_opens_only_its_key(main):
    from helpers.state_token import mint

    token = mint(KEY.encode(), "ws-a--1", 600)
    main.require_token("ws-a--1", _basic(token))
    for other in ("ws-b--2", "ws-a--10"):
        with pytest.raises(HTTPException) as refused:
            main.require_token(other, _basic(token))
        assert refused.value.status_code == 401


def test_the_shared_token_opens_any_key_and_nothing_else_does(main):
    main.require_token("ws-b--2", "Bearer shared")
    for bad in (None, "Bearer nope", _basic("nope"), "Basic !!!"):
        with pytest.raises(HTTPException):
            main.require_token("ws-b--2", bad)


def test_a_key_is_one_path_segment(main):
    for bad in ("../etc", ".hidden", "a/b", ""):
        with pytest.raises(HTTPException) as refused:
            main.require_token(bad, "Bearer shared")
        assert refused.value.status_code == 404


def test_same_rule_as_the_api():
    api = Path(__file__).resolve().parents[2] / "sld-api-backend/src/deploy/domain/state_token.py"
    here = Path(__file__).resolve().parents[1] / "helpers/state_token.py"
    body = lambda p: p.read_text().split('"""', 2)[2]  # noqa: E731
    assert body(api) == body(here)
