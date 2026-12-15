# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)


import redis
from celery.utils.log import get_task_logger

from config.api import settings
from config.celery_config import celery_app
from src.worker.application.pipeline import Pipeline
from src.worker.application.policy_gate import PolicyRefused
from src.worker.domain.entities.worker import DeployParams, DownloadGitRepoParams
from src.worker.runners import runner_from_env
from src.worker.tasks.helpers import run_dir
from src.worker.tasks.helpers.metrics import push_metric

r = redis.Redis(
    host=settings.CACHE_SERVER,
    port=6379,
    db=2,
    decode_responses=True,
)

logger = get_task_logger(__name__)


def _run_job(task, payload: dict, name: str) -> dict:
    """Dispatch only: lock, hand the job to the configured runner, unlock, retry."""
    payload["task_id"] = task.request.id
    params = DeployParams(**payload)
    pipeline = Pipeline(params=params)

    def progress(state: str, step: int, total: int) -> None:
        task.update_state(state=state, meta={"done": f"{step} of {total}"})

    try:
        pipeline.locked_task()
        return runner_from_env().run(name, params, progress)
    except PolicyRefused:  # a policy decision, not a hiccup: the task fails with its reason
        raise
    except Exception as err:
        countdown, retries = RETRIES.get(name, (settings.TASK_RETRY_INTERVAL, None))
        task.retry(
            countdown=countdown,
            exc=err,
            max_retries=settings.TASK_MAX_RETRY if retries is None else retries,
        )
    finally:
        pipeline.unlock_task()


# Destroy retries once, quickly; power never (a retry would read the zeros it wrote).
RETRIES = {"pipeline Destroy": (5, 1), "pipeline PowerOff": (0, 0), "pipeline PowerOn": (0, 0)}


@celery_app.task(
    bind=True, acks_late=True, time_limit=settings.DEPLOY_TMOUT, name="pipeline Deploy"
)
@push_metric()
def pipeline_deploy(self, params: DeployParams):
    return _run_job(self, params, "pipeline Deploy")


@celery_app.task(bind=True, acks_late=True, name="pipeline Destroy")
@push_metric()
def pipeline_destroy(self, params: DeployParams):
    return _run_job(self, params, "pipeline Destroy")


@celery_app.task(bind=True, acks_late=True, name="pipeline Plan")
@push_metric()
def pipeline_plan(self, params: DeployParams):
    return _run_job(self, params, "pipeline Plan")


@celery_app.task(bind=True, acks_late=True, name="pipeline Drift")
@push_metric()
def pipeline_drift(self, params: DeployParams):
    return _run_job(self, params, "pipeline Drift")


@celery_app.task(bind=True, acks_late=True, name="pipeline Import")
@push_metric()
def pipeline_import(self, params: DeployParams):
    """Brownfield adoption: config + plan, then ask for the gated apply's approval."""
    return _run_job(self, params, "pipeline Import")


@celery_app.task(bind=True, acks_late=True, name="pipeline PowerOff")
@push_metric()
def pipeline_power_off(self, params: DeployParams):
    return _run_job(self, params, "pipeline PowerOff")


@celery_app.task(bind=True, acks_late=True, name="pipeline PowerOn")
@push_metric()
def pipeline_power_on(self, params: DeployParams):
    return _run_job(self, params, "pipeline PowerOn")


@celery_app.task(bind=True, acks_late=True, time_limit=settings.GIT_TMOUT, name="pipeline git pull")
def pipeline_git_pull(
    self,
    params: DownloadGitRepoParams,
):
    params = DownloadGitRepoParams(**params)
    pipeline = Pipeline(params=params)
    try:
        self.update_state(state="PULLING", meta={"done": "1 of 2"})
        git_result = pipeline.download_git_repo()
        if git_result["rc"] != 0:
            raise Exception(git_result.get("stdout"))

        self.update_state(state="GET_VARS_AS_JSON", meta={"done": "2 of 2"})
        get_vars_result = pipeline.get_variables()
        if get_vars_result["rc"] != 0:
            raise Exception(get_vars_result.get("stdout"))
        get_vars_result["tfvars"] = git_result["tfvars"]
        return get_vars_result
    except Exception as err:
        self.retry(countdown=1, exc=err, max_retries=settings.TASK_MAX_RETRY)
    finally:
        run_dir.cleanup(params.run_identity)


# Registered on the same app the worker runs (--app src.worker.tasks.terraform_worker).
from src.worker.tasks import account_check  # noqa: E402,F401
