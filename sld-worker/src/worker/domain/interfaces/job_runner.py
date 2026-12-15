# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where a job runs. The Celery task only dispatches; a runner executes the steps."""

from collections.abc import Callable
from typing import Protocol

from src.worker.domain.entities.worker import DeployParams

Progress = Callable[[str, int, int], None]


class JobRunner(Protocol):
    def run(self, task: str, params: DeployParams, progress: Progress) -> dict:
        """The job's result dict; raises when the job could not run or failed."""
        ...
