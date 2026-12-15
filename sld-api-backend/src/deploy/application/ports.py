# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What running a deployment needs from the outside: its stack, its credentials, the
queue, and the records of what was sent. Every record is committed as it is written, so
a job that left is never forgotten."""

from typing import Protocol

from src.shared.contracts.tasks import DeployParams


class JobDesk(Protocol):
    """One workspace's jobs: what they are made of, the queue, and their records."""

    def stack(self, name: str):
        """The stack by name; refused when there is none."""

    async def cloud_secrets(self, stack_name: str, environment: str, squad: str) -> dict:
        """The credentials of the account bound there; refused without one."""

    def git_token(self, git_repo: str, squad: str) -> str: ...

    def new_state_key(self) -> str: ...

    def send(self, action: str, params: DeployParams) -> str:
        """Queue the job and answer its task id. The workspace's policies may refuse it,
        and then nothing was sent and the deployment is free again."""

    def open_deployment(self, **fields): ...

    def point_at_task(self, deploy_id: int, action: str, task_id: str) -> None: ...

    def open_task(self, **fields): ...


class LaunchDesk(JobDesk, Protocol):
    """What the first run of a new deployment also needs."""

    def checked_variables(
        self, stack, variables: dict | None, tfvar_file: str | None, stored: dict | None, user
    ) -> dict:
        """What the worker gets; refused when the stack's form or the user's reach says no."""

    def ensure_free_name(self, name: str, squad: str, environment: str, stack: str) -> None: ...

    def hold(self, state_key: str) -> None:
        """Take the deployment's lock: the job releases it, or send when it is refused."""

    def check_cron(self, cron: str | None) -> None: ...

    def require_approval(self, deploy_id: int) -> None: ...

    def announce_start(self, deployment, deploy, squad: str, task_id: str) -> None: ...

    def scan(self, stack, squad: str, environment: str, username: str) -> None: ...

    def mirror_schedules(self, deploy_id: int, user_id: int) -> None: ...

    def is_refusal(self, error: Exception) -> bool:
        """Whether the error already says why and with which status."""


class RunDesk(JobDesk, Protocol):
    """What another run of a deployment also needs."""

    def deployment(self, deploy_id: int):
        """The deployment; refused when there is none."""

    def settle_power(self, deploy_id: int) -> None:
        """Learn the previous power job before a new one replaces it."""

    def saved_power(self, deploy_id: int) -> dict: ...

    def record_power(self, deploy_id: int, action: str, task_id: str) -> None: ...
