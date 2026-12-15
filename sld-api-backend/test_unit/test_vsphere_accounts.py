# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import pytest

from src.cloud_accounts.domain.providers import checked_credentials, checked_settings, spec_of
from src.deploy.domain.cloud import cloud_of
from src.shared_kernel.domain.errors import ValidationFailedError
from test_unit.test_v2_ssh_accounts import acme, api, checks  # noqa: F401 (fixtures)

SPEC = spec_of("vsphere")


def test_a_vsphere_account_is_a_vcenter_user_and_password():
    settings = checked_settings(SPEC, {"vcenter": "VCenter.Example.com", "datacenter": " dc1 "})
    assert settings == {
        "vcenter": "vcenter.example.com",
        "datacenter": "dc1",
        "use_unverified_ssl": False,
    }
    assert checked_credentials(SPEC, {"user": "admin", "password": "p"})["password"] == "p"
    for bad in ("https://vcenter.example.com", "vc.example.com/sdk", "-oProxy"):
        with pytest.raises(ValidationFailedError):
            checked_settings(SPEC, {"vcenter": bad})


def test_vsphere_and_vmware_stacks_run_on_vsphere():
    prefixes = {"vsphere": ["vsphere", "vmware"]}
    assert cloud_of("vmware_vm", None, prefixes) == cloud_of("vsphere_vm", None, prefixes)
    assert cloud_of("vmware_vm", None, prefixes) == "vsphere"


def test_the_password_never_comes_back(api, acme, monkeypatch):  # noqa: F811
    from src.cloud_accounts.infrastructure import ssh_host

    monkeypatch.setattr(ssh_host, "public_address", lambda host, port, *a: host)
    body = {
        "provider": "vsphere",
        "name": "lab",
        "settings": {"vcenter": "vcenter.example.com", "datacenter": "dc1"},
        "credentials": {"user": "administrator@vsphere.local", "password": "s3cret"},
        "bindings": [{"project": acme["project"]["slug"], "environment": acme["env"]["id"]}],
    }
    made = api.post(f"{acme['base']}/cloud-accounts", json=body, headers=acme["h"])
    assert made.status_code == 201, made.text
    assert "s3cret" not in made.text
    url = f"{acme['base']}/cloud-accounts/{made.json()['id']}"
    moved = api.patch(url, json={"settings": {"vcenter": "other.example.com"}}, headers=acme["h"])
    assert moved.status_code == 422 and "s3cret" not in moved.text
    only_user = {"settings": {"vcenter": "other.example.com"}, "credentials": {"user": "x"}}
    refused = api.patch(url, json=only_user, headers=acme["h"])
    assert refused.status_code == 422  # the stored password never follows a new vCenter
    unverified = {"settings": {"vcenter": "vcenter.example.com", "use_unverified_ssl": True}}
    assert api.patch(url, json=unverified, headers=acme["h"]).status_code == 422


def test_a_private_vcenter_needs_the_operator(monkeypatch):
    from src.cloud_accounts.infrastructure import ssh_host

    monkeypatch.setattr(ssh_host.config, "VSPHERE_HOST_ALLOWLIST", [])
    with pytest.raises(ValidationFailedError):
        ssh_host.check_vcenter_host({"vcenter": "127.0.0.1"})
    monkeypatch.setattr(ssh_host.config, "VSPHERE_HOST_ALLOWLIST", ["127.0.0.1"])
    ssh_host.check_vcenter_host({"vcenter": "127.0.0.1"})
