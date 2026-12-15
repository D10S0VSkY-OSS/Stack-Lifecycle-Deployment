# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the cloud account use cases need from outside: the workspace's accounts and the
clouds themselves. Accounts and bindings are records read and changed by attribute."""

import uuid
from typing import Any, Protocol

from src.shared_kernel.domain.pagination import PageRequest


class CloudAccounts(Protocol):
    """One workspace's accounts and bindings. Nothing is kept until commit, but for
    settle, which keeps a finished check at once."""

    def page(self, request: PageRequest, only: set[uuid.UUID] | None = None) -> list: ...

    def find(self, ref: str) -> Any | None: ...

    def name_taken(self, name: str, but: uuid.UUID | None = None) -> bool: ...

    def create(self, credentials: dict, variables: dict, **fields) -> Any: ...

    def secrets_of(self, account) -> tuple[dict, dict]:
        """(credentials, variables) in the clear."""
        ...

    def store_secrets(self, account, credentials: dict, variables: dict) -> None: ...

    def delete(self, account) -> None: ...

    def commit(self) -> None: ...

    def bindings_of(self, account_id: uuid.UUID) -> list: ...

    def all_bindings(self) -> list: ...

    def bind(self, account, scope: tuple) -> Any:
        """scope: (project id, environment id, all projects)."""
        ...

    def unbind(self, binding) -> None: ...

    def scope_taken(self, provider: str, scope: tuple, but=None) -> bool: ...

    def used_by_deployments(self, binding) -> bool: ...

    def pod_role_allowed(self) -> bool:
        """Whether the operator lets this workspace run as the worker's own role."""
        ...

    def settle(self, account_id: uuid.UUID, seen_task: str, values: dict) -> bool:
        """False when a newer check replaced the one seen."""
        ...


class Clouds(Protocol):
    """The clouds as this install reaches them."""

    keyless: bool  # SLD signs run tokens, so an account may carry no key

    def check_destination(self, provider: str, settings: dict) -> None:
        """Refuses (ValidationFailedError) settings naming a host SLD must not call."""
        ...

    def check_now(self, account) -> tuple[str, str | None] | None:
        """(status, reason) for a provider the API checks itself; None: the worker does."""
        ...

    def job_credentials(self, account) -> object:
        """The account's credentials in the worker's shape."""
        ...


class CheckQueue(Protocol):
    def enqueue(self, provider: str, secreto) -> str:
        """The check task's id."""
        ...

    def outcome(self, task_id: str) -> dict | None:
        """{status, reason} once the check ended; None while it runs."""
        ...
