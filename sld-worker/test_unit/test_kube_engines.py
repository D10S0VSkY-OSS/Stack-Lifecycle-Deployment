# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import json

import pytest
from cryptography.fernet import Fernet

from config.api import settings
from src.worker.domain.interfaces.engine import EngineOptionsError
from src.worker.providers.engines.helm import VALUES_FILE, HelmEngine
from src.worker.providers.engines.kustomize import KustomizeEngine
from src.worker.security import kube_target
from src.worker.security.providers_credentials import tenant_may_set
from test_unit.conftest import with_engine

HELM, KUSTOMIZE = HelmEngine(), KustomizeEngine()


def encrypt(value: str) -> str:
    return Fernet(settings.SECRET_VAULT).encrypt(value.encode()).decode()


CA = "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n"


def test_helm_plans_a_server_dry_run_and_applies_with_wait(params, workspace):
    chart = with_engine(params, "helm", chart="charts/web", namespace="web")
    [plan] = HELM.commands("plan", chart, workspace)
    [apply] = HELM.commands("apply", chart, workspace)
    assert plan[1:5] == ["upgrade", "--install", "vpc", "charts/web"] and "--dry-run=server" in plan
    assert f"--values={VALUES_FILE}" in apply and "--wait" in apply
    [destroy] = HELM.commands("destroy", chart, workspace)
    assert (
        destroy[1:3] == ["uninstall", "vpc"]
        and ["--namespace", "web"] == destroy[3:5]
        and "--ignore-not-found" in destroy
    )


def test_helm_builds_locked_dependencies_first(params, workspace):
    (workspace.path / "Chart.lock").write_text("dependencies: []\n")
    first = HELM.commands("apply", with_engine(params, "helm"), workspace)[0]
    assert first[1:] == ["dependency", "build", "."]


@pytest.mark.parametrize(
    "options",
    [
        {"chart": "../x"},
        {"chart": "--post-renderer=x"},
        {"release": "Bad_Name"},
        {"values_files": ["/etc/x"]},
        {"plugins": 1},
    ],
)
def test_bad_helm_options_are_refused(options):
    with pytest.raises(EngineOptionsError):
        HELM.validate_options(options)


def test_helm_values_are_the_variables_and_offered_from_the_chart(params, workspace):
    HELM.write_variables(with_engine(params, "helm"), workspace)
    assert "cidr: 10.0.0.0/16" in (workspace.path / VALUES_FILE).read_text()
    (workspace.path / "values.yaml").write_text("replicas: 2\nimage:\n  tag: x\nname: web\n")
    found = HELM.discover_variables(with_engine(params, "helm"), workspace)["variable"]
    assert found == {"replicas": {"default": 2}, "name": {"default": "web"}}


def test_kustomize_is_server_side_and_takes_no_variables(params, workspace):
    k = with_engine(params, "kustomize", path="overlays/dev")
    [plan] = KUSTOMIZE.commands("plan", k, workspace)
    assert plan[1:4] == ["apply", "-k", "overlays/dev"] and "--dry-run=server" in plan
    assert "--force-conflicts" not in plan and "--enable-helm" not in plan
    with pytest.raises(EngineOptionsError):
        KUSTOMIZE.write_variables(k, workspace)


def test_the_kubeconfig_pins_address_ca_and_token(tmp_path, monkeypatch):
    monkeypatch.setattr(kube_target, "OPERATOR_ALLOWLIST", frozenset({"kind:6443"}))
    monkeypatch.setattr(
        kube_target.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("172.18.0.2", 6443))]
    )
    secreto = {"server": "https://kind:6443", "ca_cert": CA, "token": encrypt("secret-token")}
    env = kube_target.materialise(secreto, tmp_path)
    config = json.loads((tmp_path / kube_target.KUBECONFIG_FILE).read_text())
    cluster = config["clusters"][0]["cluster"]
    assert cluster["server"] == "https://172.18.0.2:6443" and cluster["tls-server-name"] == "kind"
    assert config["users"][0]["user"] == {"token": "secret-token"}
    assert env == {"KUBECONFIG": str(tmp_path / kube_target.KUBECONFIG_FILE)}


def test_an_unlisted_private_cluster_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(kube_target, "OPERATOR_ALLOWLIST", frozenset())
    monkeypatch.setattr(
        kube_target.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("10.0.0.1", 443))]
    )
    with pytest.raises(kube_target.KubeRefused, match="host_not_allowed"):
        kube_target.materialise(
            {"server": "https://k", "ca_cert": CA, "token": encrypt("t")}, tmp_path
        )


@pytest.mark.parametrize(
    "name", ["KUBECONFIG", "KUBECTL_EXTERNAL_DIFF", "HELM_PLUGINS", "SLD_KUBE_API_ALLOWLIST"]
)
def test_account_variables_cannot_repoint_the_cluster(name):
    assert not tenant_may_set(name)


def test_a_chart_from_a_repository_is_fetched_by_name_and_version(params, workspace, monkeypatch):
    from src.worker.providers.engines import helm

    monkeypatch.setattr(helm, "CONTAINER_RUNNER", True)
    monkeypatch.setattr(
        helm.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("1.1.1.1", 443))]
    )
    options = {"repository": "https://charts.example.com", "chart": "redis", "version": "^19"}
    [apply] = HELM.commands("apply", with_engine(params, "helm", **options), workspace)
    assert apply[4] == "redis" and "--repo=https://charts.example.com" in apply
    assert "--version=^19" in apply and "--labels=sld-deployment=vpc" in apply


@pytest.mark.parametrize(
    "options",
    [
        {"repository": "http://charts.example.com", "chart": "redis"},
        {"repository": "https://u:p@charts.example.com", "chart": "redis"},
        {"repository": "https://charts.example.com", "chart": "../redis"},
        {"repository": "https://internal.example.com", "chart": "redis"},
        {"chart": "charts/web", "version": "1.0.0"},
    ],
)
def test_bad_chart_repositories_are_refused(options, monkeypatch):
    from src.worker.providers.engines import helm

    monkeypatch.setattr(helm, "CONTAINER_RUNNER", True)
    address = "10.0.0.5" if "internal" in options.get("repository", "") else "1.1.1.1"
    monkeypatch.setattr(helm, "CONTAINER_RUNNER", True)
    monkeypatch.setattr(helm.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (address, 443))])
    with pytest.raises(EngineOptionsError):
        HELM.validate_options(options)


def test_a_chart_repository_needs_the_container_runner(monkeypatch):
    from src.worker.providers.engines import helm

    monkeypatch.setattr(helm, "CONTAINER_RUNNER", False)
    with pytest.raises(EngineOptionsError, match="container runner"):
        HELM.validate_options({"repository": "https://charts.example.com", "chart": "redis"})
