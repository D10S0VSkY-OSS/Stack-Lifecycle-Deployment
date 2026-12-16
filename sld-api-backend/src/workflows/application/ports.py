# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What moving a workflow run on needs from the outside: the run's own records, and the
deployments its steps create through the same desk a person's deployment uses."""

from contextlib import AbstractContextManager
from typing import Protocol

from src.deploy.application.ports import JobDesk


class WorkflowDesk(JobDesk, Protocol):
    def open_run(self, workflow, username: str, variables: dict | None, action: str): ...

    def open_node(self, run_id: int, **fields): ...

    def run(self, run_id: int): ...

    def nodes(self, run_id: int) -> list: ...

    def node(self, run_id: int, key: str): ...

    def save(self) -> None: ...

    def moving(self, run_id: int) -> AbstractContextManager[bool]:
        """Held while a run is moved on; False: somebody else is moving it now."""

    def run_finished(self, run) -> None:
        """Tell the workspace's webhooks. Best effort."""

    def task_status(self, task_id: str) -> str:
        """The queue's state of a job: PENDING, STARTED, SUCCESS, FAILURE, REVOKED."""

    def outputs_of(self, state_key: str) -> dict:
        """A deployment's outputs by name; {} when they cannot be read."""

    def starter(self, username: str | None) -> tuple[object | None, bool]:
        """Who started the run, if still there, and whether they administer the place."""

    def find_deployment(self, deploy_id: int): ...

    def named_deployment(self, name: str, squad: str, environment: str): ...

    def relink(self, deploy_id: int, run_id: int, node_key: str, variables: dict) -> None: ...

    def spend_approval(self, deploy_id: int) -> None: ...

    def log_activity(self, username: str, squad: str, action: str) -> None: ...
