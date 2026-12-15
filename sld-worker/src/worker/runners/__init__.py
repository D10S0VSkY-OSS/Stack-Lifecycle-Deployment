# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Runner chosen by SLD_JOB_RUNNER: `inline` (this worker process, local and dev
only) or `container` (one throwaway `docker run --rm` per job). SaaS mode
(SLD_SAAS_MODE=true) refuses `inline`. In a cluster the same profile becomes a
Kubernetes Job (runners/kubernetes.py builds it); it joins this table once it
can run one end to end."""

import os

from src.worker.domain.interfaces.job_runner import JobRunner


class RunnerConfigError(RuntimeError):
    pass


def _inline() -> JobRunner:
    from src.worker.runners.inline import InlineRunner

    return InlineRunner()


def _container() -> JobRunner:
    from src.worker.runners.container import ContainerRunner

    return ContainerRunner.from_env()


RUNNERS = {"inline": _inline, "container": _container}


def runner_from_env() -> JobRunner:
    name = os.getenv("SLD_JOB_RUNNER", "inline").strip().lower()
    if name not in RUNNERS:
        raise RunnerConfigError(f"SLD_JOB_RUNNER must be one of {sorted(RUNNERS)}")
    if name == "inline" and os.getenv("SLD_SAAS_MODE", "").lower() == "true":
        raise RunnerConfigError("SaaS mode runs every job in its own container, never inline")
    return RUNNERS[name]()
