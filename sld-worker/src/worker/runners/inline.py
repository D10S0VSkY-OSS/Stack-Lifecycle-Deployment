# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Inside the Celery worker process: shared by every tenant, local and dev only."""

from config.api import settings
from src.worker.application.jobs import JOBS
from src.worker.application.pipeline import Pipeline
from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.job_runner import Progress
from src.worker.tasks.helpers import run_dir


class InlineRunner:
    def run(self, task: str, params: DeployParams, progress: Progress) -> dict:
        try:
            return JOBS[task](Pipeline(params=params), progress)
        finally:
            if not settings.DEBUG or task == "pipeline Destroy":
                run_dir.cleanup(params.run_identity)
