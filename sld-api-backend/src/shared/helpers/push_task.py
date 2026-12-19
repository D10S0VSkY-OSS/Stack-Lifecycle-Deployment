# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import json
import uuid
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy.orm import Session

from config.api import settings
from config.celery_config import celery_app
from src.deploy.infrastructure.job_payload import queue_of, stamp
from src.deploy.infrastructure.output_refs import with_outputs
from src.integrations.infrastructure.sql_integrations import SqlIntegrations
from src.opa_policies.infrastructure.admission_hook import admitted
from src.shared.contracts.tasks import DeployParams, DownloadGitRepoParams, TaskName
from src.shared.helpers.get_data import release_deploy_lock
from src.stacks.infrastructure import git_remotes


def _retry_policy() -> dict:
    return {
        "max_retries": settings.TASK_MAX_RETRY,
        "interval_start": settings.TASK_RETRY_INTERVAL,
    }


def _send_job(task: str, params: DeployParams, db: Session) -> str:
    """Every job leaves stamped with its tenant (ids, state token) on its queue."""
    try:
        resolved = with_outputs(db, params)  # ${deployments.<id>.outputs.<name>}
        stamped = admitted(db, task, stamp(db, resolved))  # the workspace's OPA policies
    except HTTPException:  # refused: no job will release the lock the route took
        release_deploy_lock(db, params.state_key)
        raise
    result = celery_app.send_task(
        task,
        args=[stamped.model_dump()],
        queue=queue_of(db, stamped),
        retry=True,
        retry_policy=_retry_policy(),
    )
    return result.task_id


def async_deploy(deploy_params: DeployParams, db: Session):
    return _send_job(TaskName.DEPLOY, deploy_params, db)


def async_destroy(destroy_params: DeployParams, db: Session):
    return _send_job(TaskName.DESTROY, destroy_params, db)


def async_plan(plan_params: DeployParams, db: Session):
    return _send_job(TaskName.PLAN, plan_params, db)


def async_import(import_params: DeployParams, db: Session):
    return _send_job(TaskName.IMPORT, import_params, db)


def async_drift(drift_params: DeployParams, db: Session):
    return _send_job(TaskName.DRIFT, drift_params, db)


def async_power_off(params: DeployParams, db: Session):
    return _send_job(TaskName.POWER_OFF, params, db)


def async_power_on(params: DeployParams, db: Session):
    return _send_job(TaskName.POWER_ON, params, db)


def async_account_scan(scan_id: int, provider: str, account_id: int, workspace_id):
    """Enqueue a security scan for a cloud account on the scans queue."""
    result = celery_app.send_task(
        "account scan",
        args=[
            {
                "scan_id": scan_id,
                "provider": provider,
                "account_id": account_id,
                "workspace_id": str(workspace_id),
            }
        ],
        queue="scans",
        retry=False,
    )
    return result.task_id


def async_policy_run(
    run_id: int,
    account_id: int,
    region: str,
    policy: dict,
    mode: str,
    workspace_id,
    provider: str = "aws",
):
    """Enqueue a governance/cost policy run on the scans queue. `policy` is the
    already-compiled policy document; detect mode runs as a read-only dryrun."""
    result = celery_app.send_task(
        "policy run",
        args=[
            {
                "run_id": run_id,
                "provider": provider,
                "account_id": account_id,
                "region": region,
                "policy": policy,
                "mode": mode,
                "workspace_id": str(workspace_id),
            }
        ],
        queue="scans",
        retry=False,
    )
    return result.task_id


def async_iac_scan(scan_id: int, stack_id: int, scanner: str, workspace_id):
    """Enqueue a static IaC scan of a stack's terraform on the
    same scan-worker queue (it has the DB access + git the scan needs)."""
    result = celery_app.send_task(
        "iac scan",
        args=[
            {
                "scan_id": scan_id,
                "stack_id": stack_id,
                "scanner": scanner,
                "workspace_id": str(workspace_id),
            }
        ],
        queue="scans",
        retry=False,
    )
    return result.task_id


def admit_repo(db: Session, workspace_id: str, git_repo: str) -> None:
    """The worker clones only what the API would read itself: https to github.com,
    gitlab.com or this workspace's GitLab hosts, public addresses, or a trusted git://."""
    hosts = SqlIntegrations(db, uuid.UUID(workspace_id))
    # Only their hosts matter here; the worker gets its token separately.
    git_remotes.admit(
        git_repo,
        lambda provider: [
            SimpleNamespace(base_url=r.base_url, token="") for r in hosts.of_provider(provider)
        ],
    )


def sync_git(
    stack_name: str,
    git_repo: str,
    branch: str,
    project_path: str,
    environment: str,
    squad: str,
    name: str,
    git_token: str = "",
    iac_type: str = "terraform",
    engine_options: dict | None = None,
    *,
    workspace_id: str,
    db: Session,
):
    admit_repo(db, workspace_id, git_repo)
    git_params = DownloadGitRepoParams(
        workspace_id=workspace_id,
        git_repo=git_repo,
        name=name,
        stack_name=stack_name,
        environment=environment,
        squad=squad,
        branch=branch,
        project_path=project_path,
        git_token=git_token,
        iac_type=iac_type,
        engine_options=engine_options or {},
    )
    try:
        result = celery_app.send_task(
            TaskName.GIT_PULL, args=[git_params.model_dump()], queue="squad"
        )
        task_id = result.task_id
        get_data = result.get()
        try:
            data = json.loads(get_data.get("stdout"))
        except Exception as parse_err:
            raise ValueError(get_data.get("result")) from parse_err
        return task_id, data
    except Exception as err:
        raise HTTPException(status_code=408, detail=f"{err}") from err
