# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workflow runs of the session's workspace and the deployments their steps make."""

import secrets
from collections.abc import Iterator
from contextlib import contextmanager

import requests

from config.api import settings
from src.activity_logs.infrastructure import repositories as crud_activity
from src.deploy.infrastructure import repositories as crud_deploys
from src.deploy.infrastructure.job_desk import SqlJobDesk
from src.shared.helpers import get_data
from src.shared.helpers.get_data import RELEASE_IF_OWNER, remote_state_headers
from src.shared.helpers.task_result import task_result
from src.users.infrastructure import repositories as crud_users
from src.webhooks.infrastructure import outbox
from src.workflows.infrastructure import repositories as crud

MOVING_SECONDS = 120  # longer than moving a run takes; a dead mover frees it then


class SqlWorkflowDesk(SqlJobDesk):
    def open_run(self, workflow, username: str, variables: dict | None, action: str):
        return crud.create_run(self._db, workflow.id, workflow.squad, username, variables, action)

    def open_node(self, run_id: int, **fields):
        return crud.create_node(self._db, run_id=run_id, **fields)

    def run(self, run_id: int):
        return crud.get_run(self._db, run_id)

    def nodes(self, run_id: int) -> list:
        return crud.get_run_nodes(self._db, run_id)

    def node(self, run_id: int, key: str):
        return crud.get_node(self._db, run_id, key)

    def save(self) -> None:
        crud.save(self._db)

    @contextmanager
    def moving(self, run_id: int) -> Iterator[bool]:
        key, token = f"sld:workflow-run:{run_id}", secrets.token_hex(16)
        mine = bool(get_data.r.set(key, token, nx=True, ex=MOVING_SECONDS))
        try:
            if mine:
                self._db.commit()
                self._db.expire_all()  # read what the previous mover left
            yield mine
        finally:
            if mine:
                get_data.r.eval(RELEASE_IF_OWNER, 1, key, token)

    def run_finished(self, run) -> None:
        outbox.run_finished(self._db, run)

    def task_status(self, task_id: str) -> str:
        return task_result(task_id).status

    def outputs_of(self, state_key: str) -> dict:
        """Read a node deploy's terraform outputs from remote state → {name: value}.
        Best-effort: returns {} on any error (so eventing/output-passing never breaks
        the run)."""
        try:
            r = requests.get(
                f"{settings.REMOTE_STATE}/terraform_state/{state_key}",
                timeout=5,
                headers=remote_state_headers(),
            )
            outs = (r.json() or {}).get("outputs") or {}
            return {k: (m.get("value") if isinstance(m, dict) else m) for k, m in outs.items()}
        except Exception:
            return {}

    def starter(self, username: str | None):
        user = crud_users.get_user_by_username(self._db, username=username) if username else None
        return user, bool(user) and crud_users.is_master(self._db, user)

    def find_deployment(self, deploy_id: int):
        return crud_deploys.get_deploy_by_id(self._db, deploy_id)

    def named_deployment(self, name: str, squad: str, environment: str):
        return crud_deploys.get_deploy_by_name_squad(self._db, name, squad, environment)

    def relink(self, deploy_id: int, run_id: int, node_key: str, variables: dict) -> None:
        crud_deploys.relink_workflow_deploy(self._db, deploy_id, run_id, node_key, variables)

    def spend_approval(self, deploy_id: int) -> None:
        crud_deploys.set_approved(self._db, deploy_id, False, None)

    def log_activity(self, username: str, squad: str, action: str) -> None:
        crud_activity.create_activity_log(
            db=self._db, username=username, squad=[squad], action=action
        )
