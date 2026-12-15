# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The scan worker's cloud inventory: a policy that can only list, and rows that keep
only id, name, type, place, state and a few tags."""

import importlib.util
import pathlib
import sys

import pytest

WORKER = pathlib.Path(__file__).parents[2] / "sld-prowler-worker" / "worker.py"
KEYS = {"id", "name", "type", "location", "state", "tags"}


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setenv("DB_ENGINE", "postgresql+psycopg")  # never connected here
    spec = importlib.util.spec_from_file_location("sld_prowler_worker_inventory", WORKER)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_the_policy_names_only_the_resource(worker):
    policy = worker._inventory_policy("gcp", "gcp.instance")
    assert policy == {"policies": [{"name": "inventory", "resource": "gcp.instance"}]}


def test_every_mapped_type_passes(worker):
    from src.cloud_inventory.domain.resources import RESOURCES

    for provider, kinds in RESOURCES.items():
        for kind in kinds.values():
            assert worker._inventory_policy(provider, kind)


@pytest.mark.parametrize(
    ("provider", "resource"),
    [("gcp", "aws.ec2"), ("aws", "aws.ec2; rm"), ("aws", ""), ("kubernetes", "aws.ec2")],
)
def test_anything_else_is_refused(worker, provider, resource):
    with pytest.raises(RuntimeError):
        worker._inventory_policy(provider, resource)


def test_an_aws_row_drops_user_data_and_keeps_the_name_tag(worker):
    raw = {
        "InstanceId": "i-1",
        "InstanceType": "t3.small",
        "Placement": {"AvailabilityZone": "eu-west-1a"},
        "State": {"Name": "running"},
        "UserData": "c2VjcmV0",
        "Tags": [{"Key": "Name", "Value": "web"}],
    }
    row = worker._resource_row(raw)
    assert set(row) == KEYS and "c2VjcmV0" not in str(row)
    assert (row["id"], row["type"], row["location"], row["state"]) == (
        "i-1", "t3.small", "eu-west-1a", "running",
    )  # fmt: skip


def test_gcp_and_azure_rows_read_their_own_fields(worker):
    gcp = {
        "id": "123",
        "name": "vm",
        "machineType": "https://x/zones/a/machineTypes/e2-small",
        "zone": "https://x/zones/europe-west1-b",
        "status": "RUNNING",
        "labels": {"team": "a"},
        "metadata": {"items": [{"key": "startup-script", "value": "secret"}]},
    }
    row = worker._resource_row(gcp)
    assert (row["type"], row["location"], row["tags"]) == (
        "e2-small",
        "europe-west1-b",
        {"team": "a"},
    )
    assert "secret" not in str(row)
    azure = {"id": "/sub/vm1", "name": "vm1", "location": "westeurope",
             "properties": {"provisioningState": "Succeeded"}, "tags": {"env": "dev"}}  # fmt: skip
    assert worker._resource_row(azure)["state"] == "Succeeded"
