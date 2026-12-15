# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the workspace's policies say about one input, and the engine port."""

import uuid
from dataclasses import dataclass, field
from typing import Protocol

from src.shared_kernel.domain.errors import UnavailableError


class PolicyUnavailableError(UnavailableError):
    """OPA down, slow, or not holding what the API pushed: apply is refused."""

    code = "POLICY_UNAVAILABLE"


@dataclass(frozen=True)
class Verdict:
    denies: tuple[str, ...] = ()
    require_plan_json: bool = False

    @property
    def allowed(self) -> bool:
        return not self.denies


@dataclass(frozen=True)
class Module:
    module_id: str
    package: str
    rego: str


@dataclass(frozen=True)
class Bundle:
    """Every enabled policy of a workspace, as OPA must hold it."""

    workspace_id: uuid.UUID
    modules: tuple[Module, ...] = field(default=())
    version: str = ""


class PolicyEngine(Protocol):
    def push(self, module: Module) -> None:
        """Compile and load; ValidationFailedError when it does not compile."""

    def remove(self, module_id: str) -> None: ...

    def module_ids(self, prefix: str) -> list[str]: ...

    def query(self, path: str, document: dict | None) -> object:
        """The document at data.<path>, with the input; None when undefined."""


class PolicyChecker(Protocol):
    """Unvetted Rego goes here, never to the serving engine."""

    def ast_of(self, rego: str) -> dict:
        """The AST of a module that compiles; ValidationFailedError otherwise."""

    def evaluate(self, rego: str, query: str, document: dict) -> object: ...


def verdict_of(result: object) -> Verdict:
    """deny and require_plan_json of a policy package or of the decision package."""
    found = result if isinstance(result, dict) else {}
    denies = sorted({str(message) for message in found.get("deny") or ()})
    return Verdict(denies=tuple(denies), require_plan_json=found.get("require_plan_json") is True)
