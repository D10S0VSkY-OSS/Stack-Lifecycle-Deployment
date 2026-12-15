# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One throwaway container per job (`docker run --rm`), with the least it needs.

Non-root, read-only root filesystem, a tmpfs work dir (exec: terraform providers
run from it), no capabilities, no new privileges, cpu/memory/pids limits, no
docker socket and no host mounts, except the operator's provider mirror, read-only
and for the read-back step only. It gets a network of its own (job_network.py):
internal, no IPv4 on the host's bridge, nothing else on it but the egress proxy
container (SLD_RUNNER_EGRESS), so neither the host's ports, SLD's services nor
other jobs are reachable; the job goes out only through that proxy
(egress_proxy.py), which admits the allowlisted cloud, registry and remote-state
hosts.
"""

import json
import logging
import os
import subprocess
from dataclasses import dataclass
from functools import partial

from src.worker.application.jobs import APPLY_STAGE, PLAN_STAGE, SHOW_STAGE
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.provider_allowlist import ProviderTrustSettings
from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.job_runner import Progress
from src.worker.domain.services.command import publish
from src.worker.runners.gated_deploy import DEPLOY, StageOutputError, gated_deploy
from src.worker.runners.job_document import (
    LOG,
    PROGRESS,
    REFUSED,
    RESULT,
    job_document,
    offline_document,
)
from src.worker.runners.job_network import PROXY_ALIAS, job_network
from src.worker.security.aws_endpoint import ALLOWLIST_ENV

log = logging.getLogger(__name__)
UID = "10000:10000"  # user `sld` of the worker image
# The job's stdout is tenant-controlled: bounded per line and in total.
MAX_LINE = 64 * 1024
MAX_RESULT = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MIRROR_IN_JOB = "/mirror"


class JobOutputError(StageOutputError):
    pass


@dataclass(frozen=True)
class ContainerProfile:
    image: str
    egress: str = "sld-egress"
    cpus: str = "2"
    memory: str = "2g"
    pids: str = "512"
    work_size: str = "4g"
    remote_state: str = ""
    proxy: str = ""
    docker: str = "docker"
    provider_mirror: str = ""  # a path the docker daemon sees
    endpoint_allowlist: str = ""  # the operator's AWS endpoints (security/aws_endpoint.py)

    @classmethod
    def from_env(cls) -> ContainerProfile:
        image = os.getenv("SLD_RUNNER_IMAGE", "").strip()
        if not image:
            raise RuntimeError("SLD_JOB_RUNNER=container needs SLD_RUNNER_IMAGE")
        env = os.getenv
        return cls(
            image=image,
            egress=env("SLD_RUNNER_EGRESS", "sld-egress"),
            cpus=env("SLD_RUNNER_CPUS", "2"),
            memory=env("SLD_RUNNER_MEMORY", "2g"),
            pids=env("SLD_RUNNER_PIDS", "512"),
            work_size=env("SLD_RUNNER_WORK_SIZE", "4g"),
            remote_state=env("SLD_RUNNER_REMOTE_STATE", env("SLD_REMOTE_STATE", "")),
            proxy=env("SLD_RUNNER_PROXY", f"http://{PROXY_ALIAS}:3128"),
            docker=env("SLD_RUNNER_DOCKER", "docker"),
            provider_mirror=ProviderTrustSettings().provider_mirror,
            endpoint_allowlist=env(ALLOWLIST_ENV, ""),
        )


def _tmpfs(path: str, size: str) -> list[str]:
    return ["--tmpfs", f"{path}:rw,exec,nosuid,nodev,size={size},uid=10000,gid=10000,mode=0700"]


def _proxied(proxy: str) -> list[str]:
    """Every tool the job runs (terraform, providers, git, the clouds' SDKs) honours these."""
    if not proxy:
        return []
    names = ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy")
    return [arg for name in names for arg in ("-e", f"{name}={proxy}")]


def mirror_mount(path: str) -> list[str]:
    """The dispatcher-verified provider mirror, read-only, where trusted_show looks."""
    if not path:
        return []
    mount = f"type=bind,source={path},target={MIRROR_IN_JOB},readonly"
    return ["--mount", mount, "-e", f"SLD_TF_PROVIDER_MIRROR={MIRROR_IN_JOB}"]


def docker_argv(profile: ContainerProfile, name: str, network: str, mirror: str = "") -> list[str]:
    """The whole profile in one place, so a test can read it line by line."""
    return [
        profile.docker, "run", "--rm", "-i", "--name", name,
        "--user", UID,
        "--read-only",
        *_tmpfs("/work", profile.work_size),
        *_tmpfs("/tmp", profile.work_size),
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--cpus", profile.cpus, "--memory", profile.memory, "--pids-limit", profile.pids,
        "--network", network,
        "-e", "HOME=/work", "-e", "SLD_WORK_DIR=/work", "-e", "TMPDIR=/tmp",
        "-e", "SLD_LOG_SINK=stdout", "-e", f"SLD_REMOTE_STATE={profile.remote_state}",
        "-e", f"{ALLOWLIST_ENV}={profile.endpoint_allowlist}",
        *_proxied(profile.proxy),
        *mirror_mount(mirror),
        "--workdir", "/app",
        profile.image,
        "python", "-m", "src.worker.runners.job_main",
    ]  # fmt: skip


def _read_line(stream) -> str:
    """One line, at most MAX_RESULT long; an overflowing line is drained, not kept."""
    line = stream.readline(MAX_RESULT)
    if len(line) == MAX_RESULT and not line.endswith("\n"):
        while (rest := stream.readline(MAX_LINE)) and not rest.endswith("\n"):
            pass
        raise JobOutputError("job output line over the limit")
    return line


def bounded_lines(stream):
    """Lines of the job's stdout; log lines over MAX_LINE are cut, and over MAX_TOTAL
    the job is stopped (JobOutputError: the caller removes the container)."""
    total = 0
    while line := _read_line(stream):
        total += len(line)
        if total > MAX_TOTAL:
            raise JobOutputError("job output over the limit")
        line = line.rstrip("\n")
        yield line if line.startswith(RESULT) else line[:MAX_LINE]


SUFFIX = {PLAN_STAGE: "-plan", SHOW_STAGE: "-show", APPLY_STAGE: "-apply"}
DOCUMENTS = {SHOW_STAGE: offline_document}  # the read-back step gets no credentials
# A job may only refuse its own step; denying is the dispatcher's alone.
JOB_REFUSALS = ("PLAN_TAMPERED:", "POLICY_UNAVAILABLE:")


class ContainerRunner:
    def __init__(self, profile: ContainerProfile):
        self.profile = profile

    @classmethod
    def from_env(cls) -> ContainerRunner:
        return cls(ContainerProfile.from_env())

    def _relay(self, line: str, channel: str, progress: Progress) -> dict | None:
        if line.startswith(LOG):
            publish(channel, line[len(LOG) :])
        elif line.startswith(PROGRESS):
            state, step, total = line[len(PROGRESS) :].split()
            progress(state, int(step), int(total))
        elif line.startswith(RESULT):
            return json.loads(line[len(RESULT) :])
        elif line.startswith(REFUSED) and line[len(REFUSED) :].startswith(JOB_REFUSALS):
            raise PolicyRefused(line[len(REFUSED) :])
        else:
            log.info("job %s: %s", channel, line)
        return None

    def run(self, task: str, params: DeployParams, progress: Progress) -> dict:
        name = f"sld-job-{params.task_id or 'adhoc'}"
        profile = self.profile
        with job_network(profile.docker, f"{name}-net", profile.egress) as network:
            stage = partial(self._stage, name=name, network=network)
            if task == DEPLOY and params.policy_gate:
                return gated_deploy(stage, params, progress)
            return stage(task, params, progress, {})

    def _stage(self, task, params, progress, extra, *, name, network) -> dict:
        document = DOCUMENTS.get(task, job_document)(task, params, extra)
        mirror = self.profile.provider_mirror if task == SHOW_STAGE else ""
        name += SUFFIX.get(task, "")
        return self._run_in(name, network, document, params, progress, mirror)

    def _run_in(self, name, network, document, params, progress, mirror="") -> dict:
        process = subprocess.Popen(
            docker_argv(self.profile, name, network, mirror),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        result = None
        try:
            process.stdin.write(document.decode() + "\n")
            process.stdin.close()
            for line in bounded_lines(process.stdout):
                result = self._relay(line, params.task_id, progress) or result
            process.wait()
        finally:
            if process.poll() is None:  # the Celery time limit hit: never leave it running
                subprocess.run([self.profile.docker, "rm", "-f", name], check=False)
        if process.returncode != 0 or result is None:
            raise RuntimeError(f"job container {name} failed (exit {process.returncode})")
        return result
