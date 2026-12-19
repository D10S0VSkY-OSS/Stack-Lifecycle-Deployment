# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The scan worker's Kubernetes path (a plugin-free kubeconfig, the audit report parser) and
where its git clone may go."""

import importlib.util
import json
import pathlib
import sys

import pytest

WORKER = pathlib.Path(__file__).parents[2] / "sld-scanner" / "worker.py"
CHECK = {"ID": "runAsRootAllowed", "Message": "Should not run as root", "Category": "Security"}
REPORT = {
    "Results": [
        {
            "Kind": "Deployment",
            "Namespace": "shop",
            "Name": "web",
            "Results": {"replicas": {"ID": "x", "Success": True, "Severity": "warning"}},
            "PodResult": {
                "Results": {"hostNetwork": {"ID": "h", "Success": False, "Severity": "danger"}},
                "ContainerResults": [
                    {
                        "Name": "app",
                        "Results": {"root": CHECK | {"Success": False, "Severity": "warning"}},
                    },
                    {
                        "Name": "side",
                        "Results": {"tag": {"ID": "t", "Success": False, "Severity": "ignore"}},
                    },
                ],
            },
        }
    ]
}


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setenv("DB_ENGINE", "postgresql+psycopg")  # never connected here
    spec = importlib.util.spec_from_file_location("sld_scanner_kube", WORKER)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def test_the_audit_report_becomes_pass_fail_and_findings(worker, tmp_path):
    (tmp_path / "polaris.json").write_text(json.dumps(REPORT))
    passc, failc, summary = worker._parse_polaris(str(tmp_path))
    found = json.loads(summary)
    assert (passc, failc) == (1, 2)  # an "ignore" check is no finding
    assert found["severity"]["high"] == 1 and found["severity"]["medium"] == 1
    assert {f["resource"] for f in found["findings"]} == {
        "Deployment/shop/web",
        "Deployment/shop/web (app)",
    }


def test_no_report_scores_nothing(worker, tmp_path):
    assert worker._parse_polaris(str(tmp_path))[:2] == (0, 0)


def test_the_kubeconfig_holds_only_server_ca_and_token(worker, monkeypatch, tmp_path):
    settings = {"server": "https://k8s:6443", "ca_cert": "PEM"}
    monkeypatch.setattr(worker, "_account", lambda *a: ({"token": "t" * 20}, settings, None))
    monkeypatch.setattr(
        worker.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("8.8.8.8", 6443))]
    )
    env, args = worker._kube_env("ws", 1, str(tmp_path))
    config = json.loads((tmp_path / "kubeconfig").read_text())
    assert args == [] and env["KUBECONFIG"] == str(tmp_path / "kubeconfig")
    assert env["HOME"] == str(tmp_path)
    assert config["users"] == [{"name": "scan", "user": {"token": "t" * 20}}]
    cluster = config["clusters"][0]["cluster"]
    assert (cluster["server"], cluster["tls-server-name"]) == ("https://8.8.8.8:6443", "k8s")
    assert env["HTTPS_PROXY"] == "" and env["NO_PROXY"] == "*"
    assert (tmp_path / "kubeconfig").stat().st_mode & 0o077 == 0
    monkeypatch.setattr(worker, "_account", lambda *a: ({}, settings, None))
    with pytest.raises(RuntimeError, match="incomplete"):
        worker._kube_env("ws", 1, str(tmp_path / "x"))


def test_a_private_server_needs_the_operators_allowlist(worker, monkeypatch):
    monkeypatch.setattr(
        worker.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("10.0.0.5", 6443))]
    )
    monkeypatch.delenv("SLD_KUBE_API_ALLOWLIST", raising=False)
    with pytest.raises(RuntimeError, match="non-public"):
        worker._pinned_server("https://k8s.internal:6443")
    monkeypatch.setenv("SLD_KUBE_API_ALLOWLIST", "k8s.internal:6443")
    assert worker._pinned_server("https://k8s.internal:6443") == (
        "https://10.0.0.5:6443",
        "k8s.internal",
    )
    with pytest.raises(RuntimeError, match="https"):
        worker._pinned_server("http://k8s.internal:6443")


@pytest.mark.parametrize(
    "address", ["::ffff:10.0.0.1", "64:ff9b::a00:1", "2002:a00:1::1", "224.0.0.1", "nope"]
)
def test_wrapped_or_odd_addresses_are_not_public(worker, address):
    assert worker._public_ip(address) is False


def test_a_bad_port_is_refused(worker):
    with pytest.raises(RuntimeError, match="port"):
        worker._pinned_server("https://k8s:99999")


def test_the_repo_clone_goes_only_to_a_checked_public_address(worker, monkeypatch):
    answer = {"address": "10.0.0.5"}
    monkeypatch.setattr(
        worker.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (answer["address"], 443))]
    )
    with pytest.raises(RuntimeError, match="non-public"):
        worker._repo_env("https://gitlab.internal/a/b.git")
    answer["address"] = "140.82.112.3"
    env = worker._repo_env("https://github.com/a/b.git")
    assert env["GIT_CONFIG_VALUE_1"] == "github.com:443:140.82.112.3"
    assert env["GIT_CONFIG_VALUE_0"] == "false" and env["GIT_ALLOW_PROTOCOL"] == "https:git"
    for url in ("git@github.com:a/b.git", "ssh://h/a", "file:///etc", "git://evil/a"):
        with pytest.raises(RuntimeError, match="Unsupported"):
            worker._repo_env(url)
