# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A deployment's webhook only reaches public https hosts, on save and on send."""

import pytest
from pydantic import TypeAdapter, ValidationError

from src.deploy.application.dto import WebhookUrl
from src.shared.eventing import dispatcher


@pytest.mark.parametrize(
    "url",
    [
        "http://hooks.example.com/x",
        "https://user:pw@hooks.example.com/x",
        "file:///etc",
        "gopher://x",
    ],
)
def test_only_https_without_credentials_is_saved(url):
    with pytest.raises(ValidationError):
        TypeAdapter(WebhookUrl).validate_python(url)


def test_a_normal_https_hook_is_saved():
    assert TypeAdapter(WebhookUrl).validate_python("https://hooks.example.com:8443/t/abc?x=1")


@pytest.mark.parametrize(
    "url",
    [
        "https://100.100.100.200/latest",
        "https://169.254.169.254/",
        "https://10.0.0.5/",
        "https://localhost/",
    ],
)
def test_internal_addresses_are_never_called(url):
    result = dispatcher._send_webhook(url, b"{}", "")
    assert "blocked" in result["error"]
