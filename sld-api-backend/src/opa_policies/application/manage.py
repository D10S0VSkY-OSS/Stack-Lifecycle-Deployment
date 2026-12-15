# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Create, change and delete a workspace's policies. A policy is saved only after
OPA compiled it; then the workspace's bundle is pushed again."""

import uuid
from typing import Protocol

from src.opa_policies.application.dto import OpaPolicyIn
from src.opa_policies.application.engine_sync import bundle_of, checked, module_of, push_bundle
from src.opa_policies.domain.verdict import PolicyEngine, PolicyUnavailableError
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError, NotFoundError


class OpaPolicies(Protocol):
    """One workspace's policies. Nothing is kept until commit."""

    workspace_id: uuid.UUID

    def enabled(self) -> list: ...

    def find(self, policy_id): ...

    def named(self, name: str): ...

    def create(self, **fields):
        """The new policy, with its id."""

    def delete(self, row) -> None: ...

    def commit(self) -> None: ...


def engine_or_refuse(engine: PolicyEngine | None) -> PolicyEngine:
    if engine is None:
        raise PolicyUnavailableError("no policy engine is configured (SLD_OPA_URL)")
    return engine


def checker_or_refuse(checker):
    if checker is None:
        raise PolicyUnavailableError("no policy checker is installed (SLD_OPA_BIN)")
    return checker


def _republish(engine: PolicyEngine, repo: OpaPolicies) -> None:
    """After the commit: a failure here heals on the next decision (version check)."""
    try:
        push_bundle(engine, bundle_of(repo.workspace_id, repo.enabled()))
    except PolicyUnavailableError:
        pass


def found(repo: OpaPolicies, policy_id):
    row = repo.find(policy_id)
    if row is None:
        raise NotFoundError("no such policy")
    return row


def _assert_free_name(repo: OpaPolicies, name: str, row_id=None) -> None:
    other = repo.named(name)
    if other is not None and other.id != row_id:
        raise ConflictError(f"a policy named {name} exists", code="POLICY_NAME_TAKEN")


def create(engine, checker, repo: OpaPolicies, data: OpaPolicyIn, actor: str):
    engine = engine_or_refuse(engine)
    _assert_free_name(repo, data.name)
    checked(checker_or_refuse(checker), repo.workspace_id, data.rego)  # or 422
    row = repo.create(**data.model_dump(), updated_by=actor)
    engine.push(module_of(repo.workspace_id, row.id, data.rego, version=row.version or 1))
    repo.commit()
    _republish(engine, repo)
    return row


def update(engine, checker, repo: OpaPolicies, policy_id, data: OpaPolicyIn, actor: str):
    row = found(repo, policy_id)  # another workspace's id is 404 before anything else
    engine = engine_or_refuse(engine)
    _assert_free_name(repo, data.name, row.id)
    checked(checker_or_refuse(checker), repo.workspace_id, data.rego)
    engine.push(module_of(repo.workspace_id, row.id, data.rego, version=row.version + 1))
    for name, value in data.model_dump().items():
        setattr(row, name, value)
    row.version, row.updated_by, row.updated_at = row.version + 1, actor, utc_now()
    repo.commit()
    _republish(engine, repo)
    return row


def delete(engine, repo: OpaPolicies, policy_id) -> None:
    repo.delete(found(repo, policy_id))
    repo.commit()
    if engine is not None:
        _republish(engine, repo)
