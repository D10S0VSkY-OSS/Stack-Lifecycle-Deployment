# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Auth safety-net unit tests (Paso 0).

These pin the public behaviour of token creation/decoding and password
hashing/verification so the Paso 1 migration (python-jose -> PyJWT,
passlib -> bcrypt) can be validated without changing the contract.

Run from the service root with the service root on the path:

    PYTHONPATH=. pytest test_unit/
"""

from datetime import timedelta

import pytest

from src.shared.security.vault import get_password_hash
from src.users.application.tokens import CheckPasswd, TokenCreate, decode_access_token


def test_token_roundtrip_preserves_subject_and_sets_expiry():
    subject = 42
    token = TokenCreate(subject, expires_delta=timedelta(minutes=5)).create_access_token()

    assert isinstance(token, str) and token.count(".") == 2  # header.payload.signature

    payload = decode_access_token(data=token)
    # "sub" is always encoded as a string (see TokenCreate.create_access_token).
    assert payload["sub"] == str(subject)
    assert "exp" in payload


def test_password_hash_verifies_correct_and_rejects_wrong():
    password = "Sup3rSecret@1"
    hashed = get_password_hash(password)

    assert hashed != password  # never store plaintext
    assert CheckPasswd(password, hashed).verify_password() is True
    assert CheckPasswd("wrong-password", hashed).verify_password() is False


@pytest.mark.parametrize("subject", [1, "user-name", 99999])
def test_token_roundtrip_various_subjects(subject):
    token = TokenCreate(subject).create_access_token()
    assert decode_access_token(data=token)["sub"] == str(subject)
