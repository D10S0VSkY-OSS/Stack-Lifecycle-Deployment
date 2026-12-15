# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import base64
import datetime
import gzip
import json

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from src.clusters.application import browse, operations
from src.clusters.application.ports import APPLY
from src.clusters.domain.catalog import ADDONS, KINDS, detected
from src.clusters.domain.connection import checked_ca, checked_server, checked_token
from src.clusters.infrastructure import kube_api
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError


def _pem() -> str:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "kubernetes")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    return cert.public_bytes(serialization.Encoding.PEM).decode()


class FakeApi:
    """Answers by path; records every change."""

    def __init__(self, answers: dict):
        self.answers, self.calls = answers, []

    def get(self, path, params=None):
        found = self.answers.get(path)
        if found is None:
            raise NotFoundError("nope", "CLUSTER_NOT_FOUND")
        return found

    def patch(self, path, body, content_type, params=None):
        self.calls.append(("PATCH", path, body, content_type, params))
        return {}

    def delete(self, path):
        self.calls.append(("DELETE", path))
        return {}


@pytest.mark.parametrize(
    "url",
    ["http://k", "https://u:p@k", "https://k/path", "https://k?x=1", "https://k:99999", ""],
)
def test_a_server_is_bare_https(url):
    with pytest.raises(ValidationFailedError):
        checked_server(url)


def test_a_server_keeps_host_and_port():
    assert checked_server(" https://K.example.com:6443/ ") == "https://k.example.com:6443"


def test_the_ca_must_be_certificates():
    assert checked_ca(_pem()).startswith("-----BEGIN CERTIFICATE-----")
    for bad in ("", "not pem", "-----BEGIN CERTIFICATE-----\nxx\n-----END CERTIFICATE-----"):
        with pytest.raises(ValidationFailedError):
            checked_ca(bad)


def test_a_token_is_one_header_value():
    assert checked_token(" " + "a" * 20 + " ") == "a" * 20
    for bad in ("short", "a" * 20 + "\nX-Evil: 1", "a b" * 10):
        with pytest.raises(ValidationFailedError):
            checked_token(bad)


def test_secrets_show_key_names_only():
    item = {"metadata": {"name": "db"}, "type": "Opaque", "data": {"password": "c2VjcmV0"}}
    fields = KINDS["secrets"].summary(item)
    assert fields == {"type": "Opaque", "keys": ["password"]}
    assert "c2VjcmV0" not in json.dumps(fields)


def test_a_missing_kind_reads_as_not_installed():
    listed = browse.list_kind(FakeApi({}), "certificates", "default", None)
    assert listed.installed is False and listed.items == []


def test_listing_builds_the_namespaced_path():
    pod = {"metadata": {"name": "p", "namespace": "ns"}, "spec": {"containers": [{"name": "c"}]}}
    api = FakeApi({"/api/v1/namespaces/ns/pods": {"items": [pod]}})
    listed = browse.list_kind(api, "pods", "ns", None)
    assert listed.items[0].fields["containers"] == ["c"]


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValidationFailedError):
        browse.list_kind(FakeApi({}), "../../secrets", None, None)


def test_addons_are_detected_by_group_or_workload():
    by_key = {a.key: a for a in ADDONS}
    assert detected(by_key["cert-manager"], {"cert-manager.io"}, [])
    assert detected(by_key["cluster-autoscaler"], set(), ["cluster-autoscaler-aws"])
    assert not detected(by_key["kyverno"], {"cert-manager.io"}, ["web"])


def test_helm_releases_show_the_chart_never_the_values():
    record = {
        "chart": {"metadata": {"name": "redis", "version": "1.2.3", "appVersion": "7"}},
        "config": {"password": "hunter2"},
        "info": {"last_deployed": "2026-12-01"},
    }
    packed = base64.b64encode(base64.b64encode(gzip.compress(json.dumps(record).encode())))
    secret = {
        "metadata": {
            "namespace": "ns",
            "labels": {
                "name": "cache",
                "version": "2",
                "status": "deployed",
                "sld-deployment": "cache",
            },
        },
        "data": {"release": packed.decode()},
    }
    old = json.loads(json.dumps(secret))
    old["metadata"]["labels"]["version"] = "1"
    api = FakeApi({"/api/v1/secrets": {"items": [old, secret]}})
    [release] = browse.helm_releases(api, None)
    assert (release.chart, release.revision, release.status) == ("redis-1.2.3", 2, "deployed")
    assert "hunter2" not in release.model_dump_json()
    assert release.deployment == "cache"


def test_only_deployments_and_stateful_sets_scale():
    api = FakeApi({})
    operations.scale(api, "deployments", "ns", "web", 3)
    assert api.calls[0][1] == "/apis/apps/v1/namespaces/ns/deployments/web/scale"
    with pytest.raises(ValidationFailedError):
        operations.scale(api, "pods", "ns", "web", 3)


def test_apply_finds_the_resource_and_defaults_the_namespace():
    api = FakeApi({"/apis/apps/v1": {"resources": [
        {"name": "deployments", "kind": "Deployment", "namespaced": True},
        {"name": "deployments/scale", "kind": "Scale", "namespaced": True},
    ]}})  # fmt: skip
    manifest = "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web\n"
    out = operations.apply_manifest(api, manifest, dry_run=True)
    method, path, _body, content_type, params = api.calls[0]
    assert path == "/apis/apps/v1/namespaces/default/deployments/web"
    assert content_type == APPLY and params["dryRun"] == "All"
    assert out.objects[0].namespace == "default"


@pytest.mark.parametrize(
    "manifest",
    [
        "apiVersion: v1\nkind: Pod\nmetadata:\n  name: ../x\n",
        "apiVersion: ../v1\nkind: Pod\nmetadata:\n  name: x\n",
        "apiVersion: v1\nkind: Pod\nmetadata:\n  name: x\n  namespace: a/b\n",
        "- a list\n",
        ": not yaml : [",
    ],
)
def test_apply_refuses_names_that_would_leave_the_path(manifest):
    with pytest.raises(ValidationFailedError):
        operations.apply_manifest(FakeApi({}), manifest, dry_run=True)


def test_only_listed_private_servers_are_trusted(monkeypatch):
    monkeypatch.setattr(kube_api.settings, "KUBE_API_ALLOWLIST", ["kind-control-plane:6443"])
    assert kube_api.trusted("kind-control-plane", 6443)
    assert not kube_api.trusted("kind-control-plane", 443)
    assert not kube_api.trusted("10.0.0.1", 6443)


def test_a_private_server_is_refused_unless_listed(monkeypatch):
    monkeypatch.setattr(kube_api.settings, "KUBE_API_ALLOWLIST", [])
    with (
        pytest.raises(ValidationFailedError),
        kube_api.KubeApi("https://127.0.0.1:6443", _pem(), "t"),
    ):
        pass


def test_a_helm_release_bomb_is_not_inflated():
    bomb = base64.b64encode(base64.b64encode(gzip.compress(b"{" + b" " * (64 * 1024 * 1024))))
    secret = {
        "metadata": {"namespace": "ns", "labels": {"name": "x", "version": "1"}},
        "data": {"release": bomb.decode()},
    }
    [release] = browse.helm_releases(FakeApi({"/api/v1/secrets": {"items": [secret]}}), None)
    assert release.chart is None


def test_applying_any_manifest_is_no_system_roles():
    from src.identity.domain.permissions import SYSTEM_ROLES

    assert not any("clusters:apply" in role.permissions for role in SYSTEM_ROLES)


def test_clusters_are_the_workspace_kubernetes_accounts(sqlite_sessions):
    import uuid

    from src.cloud_accounts.infrastructure.models import CloudAccountRow
    from src.cloud_accounts.infrastructure.sealing import seal
    from src.clusters.infrastructure.account_clusters import AccountClusters, connect

    ws = uuid.uuid4()

    def account(provider, secret):
        return CloudAccountRow(
            id=uuid.uuid4(), workspace_id=ws, provider=provider, name=provider, mode="credentials",
            status="unchecked", settings={"server": "https://k:6443", "ca_cert": "x"},
            sealed_secret=secret,
        )  # fmt: skip

    kube, aws = account("kubernetes", seal({"token": "t" * 20}, {})), account("aws", None)
    bare = account("kubernetes", None)
    bare.name = "bare"
    with sqlite_sessions() as db:
        db.add_all([kube, aws, bare])
        db.commit()
        repo = AccountClusters(db, ws)
        assert {r.name for r in repo.all()} == {"kubernetes", "bare"}
        assert repo.find(str(aws.id)) is None and repo.find("nope") is None
        assert AccountClusters(db, uuid.uuid4()).find(str(kube.id)) is None
        assert connect(repo.find(str(kube.id))) is not None
        with pytest.raises(ValidationFailedError):
            connect(repo.find(str(bare.id)))
