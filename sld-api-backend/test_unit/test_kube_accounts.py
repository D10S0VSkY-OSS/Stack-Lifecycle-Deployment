# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import pytest

from src.cloud_accounts.domain.providers import checked_credentials, checked_settings, spec_of
from src.cloud_accounts.infrastructure import ssh_host
from src.deploy.domain.cloud import cloud_of
from src.shared_kernel.domain.errors import ValidationFailedError
from test_unit.test_clusters import _pem
from test_unit.test_v2_ssh_accounts import acme, api, checks  # noqa: F401 (fixtures)

SPEC = spec_of("kubernetes")


def test_a_kubernetes_account_is_server_ca_and_token():
    settings = checked_settings(SPEC, {"server": "https://K:6443/", "ca_cert": _pem()})
    assert settings["server"] == "https://k:6443"
    assert SPEC.normalize(checked_credentials(SPEC, {"token": " " + "t" * 20}))["token"] == "t" * 20
    with pytest.raises(ValidationFailedError):
        checked_credentials(SPEC, {"kubeconfig": "x"})
    with pytest.raises(ValidationFailedError):
        checked_settings(SPEC, {"server": "http://k", "ca_cert": _pem()})


def test_a_private_cluster_needs_the_operator(monkeypatch):
    from src.clusters.infrastructure import kube_api

    monkeypatch.setattr(kube_api.settings, "KUBE_API_ALLOWLIST", [])
    with pytest.raises(ValidationFailedError):
        ssh_host.check_cluster_host({"server": "https://127.0.0.1:6443"})
    monkeypatch.setattr(kube_api.settings, "KUBE_API_ALLOWLIST", ["127.0.0.1:6443"])
    ssh_host.check_cluster_host({"server": "https://127.0.0.1:6443"})


def test_k8s_stacks_run_on_kubernetes():
    assert cloud_of("k8s_redis", None, {"kubernetes": ["k8s"]}) == "kubernetes"


def test_moving_the_server_needs_the_token_again(api, acme, monkeypatch):  # noqa: F811
    from src.clusters.infrastructure import kube_api

    monkeypatch.setattr(kube_api.settings, "KUBE_API_ALLOWLIST", ["1.1.1.1:6443", "8.8.8.8:6443"])
    body = {
        "provider": "kubernetes",
        "name": "lab",
        "settings": {"server": "https://1.1.1.1:6443", "ca_cert": _pem()},
        "credentials": {"token": "t" * 20},
        "bindings": [{"project": acme["project"]["slug"], "environment": acme["env"]["id"]}],
    }
    made = api.post(f"{acme['base']}/cloud-accounts", json=body, headers=acme["h"])
    assert made.status_code == 201, made.text
    url = f"{acme['base']}/cloud-accounts/{made.json()['id']}"
    moved = {"server": "https://8.8.8.8:6443", "ca_cert": _pem()}
    refused = api.patch(url, json={"settings": moved}, headers=acme["h"])
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "TOKEN_REQUIRED"
    other_ca = {"server": "https://1.1.1.1:6443", "ca_cert": _pem()}
    refused = api.patch(url, json={"settings": other_ca}, headers=acme["h"])
    assert refused.json()["error"]["code"] == "TOKEN_REQUIRED"
    same = api.patch(url, json={"name": "lab2"}, headers=acme["h"])
    assert same.status_code == 200, same.text
    ok = api.patch(
        url, json={"settings": moved, "credentials": {"token": "u" * 20}}, headers=acme["h"]
    )
    assert ok.status_code == 200, ok.text


def test_the_api_checks_a_cluster_itself(monkeypatch):
    from types import SimpleNamespace

    from src.cloud_accounts.application.checks import queue_check
    from src.cloud_accounts.infrastructure import kube_check
    from src.cloud_accounts.infrastructure.clouds import ReachableClouds
    from src.shared_kernel.domain.errors import ForbiddenError

    class FakeApi:
        def __init__(self, *args):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, path):
            if refuse:
                raise ForbiddenError("no", "CLUSTER_UNAUTHORIZED")
            return {}

    monkeypatch.setattr(kube_check, "KubeApi", FakeApi)
    monkeypatch.setattr(kube_check, "unseal", lambda sealed: ({"token": "t"}, {}))
    account = SimpleNamespace(
        provider="kubernetes", sealed_secret=b"", settings={"server": "https://k", "ca_cert": "x"}
    )
    refuse, clouds = False, ReachableClouds(issuer=None)
    queue_check(account, checks=None, clouds=clouds)
    assert (account.status, account.reason) == ("ready", None)
    refuse = True
    queue_check(account, checks=None, clouds=clouds)
    assert (account.status, account.reason) == ("no_access", "CLUSTER_UNAUTHORIZED")
