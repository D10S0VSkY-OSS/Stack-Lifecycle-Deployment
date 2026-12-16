# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Jobs of the session's workspace: its rows, the deploy lock and the Celery queue."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from config.api import settings
from src.deploy.domain.state_key import new_state_key
from src.deploy.infrastructure import power_states
from src.deploy.infrastructure import repositories as crud_deploys
from src.deploy.infrastructure.models import Deploy
from src.deploy.infrastructure.output_refs import user_reader
from src.integrations.infrastructure.git_token import resolve_git_token
from src.scans.infrastructure import repositories as crud_scans
from src.scheduler.infrastructure import repositories as crud_scheduler
from src.shared.contracts.tasks import DeployParams
from src.shared.eventing import dispatcher as events
from src.shared.helpers.get_data import (
    check_cron_schedule,
    check_deploy_exist,
    check_deploy_task_pending_state,
    check_prefix,
    deploy,
    stack,
)
from src.shared.helpers.push_task import (
    async_deploy,
    async_destroy,
    async_drift,
    async_iac_scan,
    async_import,
    async_plan,
    async_power_off,
    async_power_on,
)
from src.shared.helpers.task_result import task_result
from src.stack_forms.infrastructure.http.deploy_guard import checked_variables
from src.tasks.infrastructure import repositories as crud_tasks
from src.tenancy.infrastructure.v1_scope import current_workspace
from src.webhooks.infrastructure import outbox

QUEUES = {
    "apply": async_deploy,
    "destroy": async_destroy,
    "plan": async_plan,
    "drift": async_drift,
    "import": async_import,
    "power_off": async_power_off,
    "power_on": async_power_on,
}


class SqlJobDesk:
    def __init__(self, db: Session) -> None:
        self._db = db

    def stack(self, name: str):
        return stack(self._db, stack_name=name)

    async def cloud_secrets(self, stack_name: str, environment: str, squad: str) -> dict:
        return await check_prefix(
            self._db, stack_name=stack_name, environment=environment, squad=squad
        )

    def git_token(self, git_repo: str, squad: str) -> str:
        return resolve_git_token(self._db, git_repo, squad)

    def new_state_key(self) -> str:
        return new_state_key(current_workspace(self._db))

    def send(self, action: str, params: DeployParams) -> str:
        return QUEUES[action](params, self._db)

    def open_deployment(self, **fields) -> Deploy:
        return crud_deploys.create_new_deploy(db=self._db, **fields)

    def point_at_task(self, deploy_id: int, action: str, task_id: str) -> None:
        crud_deploys.update_plan(self._db, deploy_id, action, task_id)

    def open_task(self, **fields):
        task = crud_tasks.create_task(db=self._db, **fields)
        outbox.task_opened(self._db, task)
        return task

    def checked_variables(self, stack, variables, tfvar_file, stored, user) -> dict:
        reader = user_reader(self._db, user)
        return checked_variables(self._db, stack, variables, tfvar_file, stored, reader=reader)

    def ensure_free_name(self, name: str, squad: str, environment: str, stack: str) -> None:
        check_deploy_exist(self._db, name, squad, environment, stack)

    def hold(self, state_key: str) -> None:
        check_deploy_task_pending_state(self._db, state_key)

    def check_cron(self, cron: str | None) -> None:
        check_cron_schedule(cron)

    def require_approval(self, deploy_id: int) -> None:
        crud_deploys.set_approval_requirement(self._db, deploy_id, True)

    def announce_start(self, deployment: Deploy, deploy, squad: str, task_id: str) -> None:
        """Lifecycle "started" event to the configured sinks (best-effort)."""
        try:
            if events.eventing_active(self._db):
                event = events.build_event(
                    action="apply",
                    status="started",
                    deployment={
                        "id": deployment.id,
                        "name": deploy.name,
                        "squad": squad,
                        "environment": deploy.environment,
                        "stack_name": deploy.stack_name,
                    },
                    task_id=task_id,
                )
                url = getattr(deploy, "webhook_url", None) or ""
                events.dispatch(self._db, event, extra_webhook_url=url)
        except Exception:  # noqa: BLE001 — eventing must never break a deploy
            pass

    def scan(self, stack, squad: str, environment: str, username: str) -> None:
        """Enqueue a static IaC security scan of the stack (best-effort). The scan
        engine is an implementation detail — not surfaced to users."""
        if not settings.SCAN_WORKER:
            return
        try:
            scanner = "checkov"
            scan_row = crud_scans.create_scan(
                self._db,
                provider="iac",
                account_id=None,
                squad=str(squad),
                environment=environment,
                username=username,
                scanner=scanner,
                target=stack.stack_name,
            )
            async_iac_scan(
                scan_id=scan_row.id,
                stack_id=stack.id,
                scanner=scanner,
                workspace_id=scan_row.workspace_id,
            )
        except Exception as err:  # never let security scanning break a deploy
            print(f"auto security scan skipped: {err}")

    def mirror_schedules(self, deploy_id: int, user_id: int) -> None:
        """Start and destroy times as 'legacy' schedules (best-effort)."""
        try:
            crud_scheduler.sync_deploy_schedules(self._db, deploy_id, user_id)
        except Exception as err:
            print(err)

    def is_refusal(self, error: Exception) -> bool:
        return isinstance(error, HTTPException)

    def deployment(self, deploy_id: int) -> Deploy:
        return deploy(self._db, deploy_id=deploy_id)

    def settle_power(self, deploy_id: int) -> None:
        power_states.settle_one(self._db, deploy_id, task_result)

    def saved_power(self, deploy_id: int) -> dict:
        return power_states.saved_of(self._db, deploy_id)

    def record_power(self, deploy_id: int, action: str, task_id: str) -> None:
        power_states.record_pending(self._db, deploy_id, action, task_id)
