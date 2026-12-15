# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Job runners: the restricted container profile, its stdin/stdout protocol, and the
setting that picks the runner (SaaS never runs a job inside the shared worker)."""

import io
import json
import sys

import pytest

from src.worker import runners
from src.worker.application import tool_env
from src.worker.runners import container, job_document, job_main, kubernetes
from src.worker.runners.container import ContainerProfile, docker_argv

PROFILE = ContainerProfile(
    image="sld-runner:test", remote_state="http://state:8080", proxy="http://sld-egress:3128"
)


def test_the_container_profile_is_the_least_a_job_needs():
    argv = docker_argv(PROFILE, "sld-job-t1", "sld-job-t1-net")
    joined = " ".join(argv)
    for flag in ("--rm", "--read-only", "--cap-drop ALL", "--security-opt no-new-privileges"):
        assert flag in joined
    assert argv[argv.index("--user") + 1] == "10000:10000"
    assert argv[argv.index("--network") + 1] == "sld-job-t1-net"  # its own network
    for limit in ("--cpus", "--memory", "--pids-limit"):
        assert limit in argv
    assert "rw,exec,nosuid,nodev" in joined  # providers run from the tmpfs work dir
    assert "docker.sock" not in joined and "-v" not in argv and "--privileged" not in argv
    assert "SLD_REMOTE_STATE_TOKEN" not in joined and "SECRET" not in joined
    assert "HTTPS_PROXY=http://sld-egress:3128" in argv  # the only way out


def test_saas_mode_refuses_the_inline_runner(monkeypatch):
    monkeypatch.setenv("SLD_SAAS_MODE", "true")
    monkeypatch.setenv("SLD_JOB_RUNNER", "inline")
    with pytest.raises(runners.RunnerConfigError, match="SaaS"):
        runners.runner_from_env()
    monkeypatch.setenv("SLD_JOB_RUNNER", "container")
    monkeypatch.setenv("SLD_RUNNER_IMAGE", "sld-runner:test")
    assert isinstance(runners.runner_from_env(), container.ContainerRunner)
    monkeypatch.setenv("SLD_JOB_RUNNER", "nope")
    with pytest.raises(runners.RunnerConfigError):
        runners.runner_from_env()


def test_the_document_carries_resolved_credentials_never_the_sealed_secret(
    params, monkeypatch, tmp_path
):
    keyfile = tmp_path / job_document.written_files(params, "")["GOOGLE_CLOUD_KEYFILE_JSON"]
    keyfile.write_text('{"k": 1}')
    resolved = {"AWS_ACCESS_KEY_ID": "AK", "GOOGLE_CLOUD_KEYFILE_JSON": str(keyfile)}
    monkeypatch.setattr(job_document, "job_credentials", lambda p: resolved)
    monkeypatch.setattr(job_document.run_dir, "base_dir", lambda identity: str(tmp_path))
    monkeypatch.setattr(job_document.run_dir, "cleanup", lambda identity: None)
    document = json.loads(job_document.job_document("pipeline Plan", params))
    assert document["params"]["secreto"] == {}
    assert document["env"] == {"AWS_ACCESS_KEY_ID": "AK"}
    assert document["files"] == {"GOOGLE_CLOUD_KEYFILE_JSON": '{"k": 1}'}


def test_a_tenant_variable_naming_a_dispatcher_file_is_never_read(params, monkeypatch, tmp_path):
    secret_file = tmp_path / "outside.txt"
    secret_file.write_text("dispatcher secret")
    run = tmp_path / "run"
    run.mkdir()
    expected = run / job_document.written_files(params, "")["GOOGLE_CLOUD_KEYFILE_JSON"]
    expected.symlink_to(secret_file)  # even at the exact path, a symlink is refused
    resolved = {
        "GOOGLE_CLOUD_KEYFILE_JSON": str(expected),
        "MY_FILE": f"{run}/../outside.txt",
    }
    monkeypatch.setattr(job_document, "job_credentials", lambda p: resolved)
    monkeypatch.setattr(job_document.run_dir, "base_dir", lambda identity: str(run))
    monkeypatch.setattr(job_document.run_dir, "cleanup", lambda identity: None)
    document = json.loads(job_document.job_document("pipeline Plan", params))
    assert document["files"] == {}
    assert "dispatcher secret" not in json.dumps(document)


def test_job_output_is_bounded(monkeypatch):
    monkeypatch.setattr(container, "MAX_LINE", 10)
    monkeypatch.setattr(container, "MAX_TOTAL", 100)
    lines = list(container.bounded_lines(io.StringIO("SLD_LOG " + "x" * 50 + "\nok\n")))
    assert lines == ["SLD_LOG xx", "ok"]
    with pytest.raises(container.JobOutputError):
        list(container.bounded_lines(io.StringIO("y" * 60 + "\n" + "z" * 60 + "\n")))
    monkeypatch.setattr(container, "MAX_RESULT", 20)
    with pytest.raises(container.JobOutputError):
        list(container.bounded_lines(io.StringIO("SLD_RESULT " + "r" * 40 + "\n")))


def test_the_job_entrypoint_runs_with_preset_credentials(params, monkeypatch, tmp_path, capsys):
    seen = {}

    def fake_plan(pipeline, progress):
        seen["env"] = tool_env.job_credentials(pipeline.params)
        progress("PLANNING", 5, 5)
        return {"rc": 0}

    monkeypatch.setitem(job_main.JOBS, "pipeline Plan", fake_plan)
    monkeypatch.setenv("SLD_WORK_DIR", str(tmp_path))
    monkeypatch.setattr(tool_env, "PRESET", None)
    document = {
        "task": "pipeline Plan",
        "params": params.model_dump() | {"secreto": {}},
        "env": {"AWS_ACCESS_KEY_ID": "AK"},
        "files": {"GOOGLE_CLOUD_KEYFILE_JSON": "{}"},
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(document)))
    assert job_main.main() == 0
    assert seen["env"]["AWS_ACCESS_KEY_ID"] == "AK"
    assert (tmp_path / "credentials" / "GOOGLE_CLOUD_KEYFILE_JSON").stat().st_mode & 0o777 == 0o600
    out = capsys.readouterr().out.splitlines()
    assert out == ["SLD_PROGRESS PLANNING 5 5", 'SLD_RESULT {"rc": 0}']


def test_the_job_container_runs_power_jobs():
    """Same table inline and in the container: power goes through the job runner."""
    assert {"pipeline PowerOff", "pipeline PowerOn"} <= set(job_main.JOBS)


def test_the_dispatcher_relays_logs_progress_and_the_result(monkeypatch):
    published, steps = [], []
    monkeypatch.setattr(container, "publish", lambda channel, line: published.append(line))
    runner = container.ContainerRunner(PROFILE)
    relay = lambda line: runner._relay(line, "t1", lambda *a: steps.append(a))  # noqa: E731
    assert relay("SLD_LOG Plan: 1 to add") is None
    assert relay("SLD_PROGRESS APPLYING 6 6") is None
    assert relay("terraform noise") is None
    assert relay('SLD_RESULT {"rc": 0}') == {"rc": 0}
    assert published == ["Plan: 1 to add"] and steps == [("APPLYING", 6, 6)]


def test_the_kubernetes_job_has_the_same_profile():
    secret, job = kubernetes.job_manifests(PROFILE, "sld-job-t1", b"{}")
    pod = job["spec"]["template"]["spec"]
    context = pod["containers"][0]["securityContext"]
    assert context["readOnlyRootFilesystem"] and context["runAsNonRoot"]
    assert context["capabilities"] == {"drop": ["ALL"]}
    assert not context["allowPrivilegeEscalation"]
    assert pod["automountServiceAccountToken"] is False and job["spec"]["backoffLimit"] == 0
    assert secret["kind"] == "Secret" and "document.json" in secret["stringData"]
    policy = kubernetes.job_network_policy(["10.0.0.0/8"])
    assert policy["spec"]["ingress"] == []


def test_only_the_read_back_sees_the_provider_mirror_read_only():
    argv = docker_argv(PROFILE, "sld-job-t1-show", "net", "/srv/mirror")
    assert "type=bind,source=/srv/mirror,target=/mirror,readonly" in argv
    assert "SLD_TF_PROVIDER_MIRROR=/mirror" in argv
    assert "--mount" not in docker_argv(PROFILE, "sld-job-t1-apply", "net")


def test_the_job_gets_the_operator_endpoint_allowlist(monkeypatch):
    monkeypatch.setenv("SLD_RUNNER_IMAGE", "sld-runner:test")
    monkeypatch.setenv("SLD_POWER_ENDPOINT_ALLOWLIST", "localstack:4566")
    profile = ContainerProfile.from_env()
    assert "SLD_POWER_ENDPOINT_ALLOWLIST=localstack:4566" in docker_argv(profile, "j", "n")
    _, job = kubernetes.job_manifests(profile, "j", b"{}")
    env = job["spec"]["template"]["spec"]["containers"][0]["env"]
    assert {"name": "SLD_POWER_ENDPOINT_ALLOWLIST", "value": "localstack:4566"} in env
