# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Integrations: connection test, and git-token host match."""

from src.integrations.domain.git_access import host_of
from src.integrations.infrastructure.connection_test import test_connection as run_connection_test


def test_connection_agent_needs_no_network():
    assert run_connection_test("agent", "key", None, None) == {"ok": True, "detail": "Stored"}
    assert run_connection_test("agent", "", None, None)["ok"] is False


def test_connection_unknown_provider():
    assert run_connection_test("nope", "k", None, None)["ok"] is False


def test_git_token_host_parsing():
    assert host_of("https://github.com/org/repo") == "github.com"
    assert host_of("https://gitlab.company.com/x/y.git") == "gitlab.company.com"
    assert host_of("") == ""
    assert host_of(None) == ""
