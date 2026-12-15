# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Unit tests for the shared vault helpers used by the provider repositories.

DB-free: exercises encrypt/decrypt round-trips and the extra_variables merge
(shared by aws/gcp/azure). Run with the repo root on PYTHONPATH, e.g.
`PYTHONPATH=. pytest test/test_07_vault.py`.
"""

from src.shared.security.vault import (
    decrypt,
    encrypt,
    merge_encrypted_extra_variables,
)


def test_encrypt_decrypt_round_trip():
    token = encrypt("AKIA-secret-123")
    assert token != "AKIA-secret-123"  # actually encrypted
    assert decrypt(token) == "AKIA-secret-123"


def test_merge_updates_drops_and_adds_keys():
    current = {"FOO": encrypt("bar"), "KEEP": encrypt("orig")}
    # Update FOO, drop KEEP (omitted), add NEW.
    merged = merge_encrypted_extra_variables(current, {"FOO": "baz", "NEW": "added"})
    assert {k: decrypt(v) for k, v in merged.items()} == {"FOO": "baz", "NEW": "added"}


def test_merge_ignores_masked_values():
    current = {"FOO": encrypt("bar"), "KEEP": encrypt("orig")}
    # A masked ("***") value keeps the original; a real value is applied.
    merged = merge_encrypted_extra_variables(current, {"FOO": "***masked***", "KEEP": "keptnew"})
    assert {k: decrypt(v) for k, v in merged.items()} == {"FOO": "bar", "KEEP": "keptnew"}


def test_merge_handles_none_current():
    merged = merge_encrypted_extra_variables(None, {"A": "1"})
    assert {k: decrypt(v) for k, v in merged.items()} == {"A": "1"}
