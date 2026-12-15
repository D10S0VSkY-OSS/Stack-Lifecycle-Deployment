# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Keep OPA holding exactly a workspace's enabled policies, and ask it.

The bundle's version (a hash of its modules) is pushed as
`data.sld.ws_<hex>.meta.version`. Before every decision the API reads it back:
undefined (OPA restarted) or different (another replica changed a policy) means
re-push everything, then decide. A workspace with no enabled policy needs no OPA.
"""

import hashlib
import uuid

from src.opa_policies.domain.rego import (
    assert_safe_ast,
    bind,
    policy_package,
)
from src.opa_policies.domain.verdict import (
    Bundle,
    Module,
    PolicyChecker,
    PolicyEngine,
    PolicyUnavailableError,
    Verdict,
    verdict_of,
)


def module_prefix(workspace_id: uuid.UUID) -> str:
    return f"ws_{workspace_id.hex}/"


def module_of(
    workspace_id: uuid.UUID, policy_id: uuid.UUID, rego: str, prefix="p", version=None
) -> Module:
    package = policy_package(workspace_id, policy_id, prefix, version)
    return Module(
        module_id=f"{module_prefix(workspace_id)}{package.rsplit('.', 1)[1]}",
        package=package,
        rego=bind(package, rego),
    )


def bundle_of(workspace_id: uuid.UUID, policies) -> Bundle:
    modules = tuple(
        module_of(workspace_id, p.id, p.rego, version=p.version) for p in policies if p.enabled
    )
    digest = hashlib.sha256()
    for module in sorted(modules, key=lambda m: m.module_id):
        digest.update(f"{module.module_id}\0{module.rego}\0".encode())
    return Bundle(workspace_id, modules, digest.hexdigest()[:16] if modules else "")


def decision_package(workspace_id: uuid.UUID) -> str:
    return f"sld.decision.ws_{workspace_id.hex}"


def _decision(bundle: Bundle) -> Module:
    """The one rule set a decision reads: the version and this bundle's policies only,
    so nothing else loaded under the workspace (a stale module) is ever consulted.
    `missing` names any of them OPA does not hold (another replica removed it): the
    caller then refuses, since an undefined package would deny nothing."""
    package = decision_package(bundle.workspace_id)
    lines = [f"package {package}", "", f'version := "{bundle.version}"', "",
             "default require_plan_json := false", ""]  # fmt: skip
    for module in bundle.modules:
        lines += [
            f"deny contains message if some message in data.{module.package}.deny",
            f"require_plan_json if data.{module.package}.require_plan_json == true",
            f'missing contains "{module.package}" if not data.{module.package}',
        ]
    return Module(f"{module_prefix(bundle.workspace_id)}decision", package, "\n".join(lines) + "\n")


def push_bundle(engine: PolicyEngine, bundle: Bundle) -> None:
    """Replace what OPA holds for the workspace with the bundle: its modules, then the
    stale ones out (a decision still naming them reports them `missing`), the
    decision last."""
    decision = _decision(bundle)
    wanted = {m.module_id for m in bundle.modules} | {decision.module_id}
    for module in bundle.modules:
        engine.push(module)
    for stale in set(engine.module_ids(module_prefix(bundle.workspace_id))) - wanted:
        engine.remove(stale)
    engine.push(decision)


def decide(engine: PolicyEngine | None, bundle: Bundle, document: dict) -> Verdict:
    """The workspace's verdict on the input; PolicyUnavailableError when OPA cannot say."""
    if not bundle.modules:
        return Verdict()
    if engine is None:
        raise PolicyUnavailableError("policies are enabled but no policy engine is configured")
    package = decision_package(bundle.workspace_id)
    if engine.query(f"{package}.version", None) != bundle.version:
        push_bundle(engine, bundle)
    result = engine.query(package, document)
    if not isinstance(result, dict) or result.get("version") != bundle.version:
        raise PolicyUnavailableError("the policy engine does not hold this workspace's policies")
    if result.get("missing"):
        raise PolicyUnavailableError("the policy engine lost some of this workspace's policies")
    return verdict_of(result)


def checked(checker: PolicyChecker, workspace_id: uuid.UUID, rego: str) -> Module:
    """The vetted module, judged on its AST outside the serving OPA."""
    module = module_of(workspace_id, uuid.uuid4(), rego, prefix="check")
    assert_safe_ast(workspace_id, checker.ast_of(module.rego))
    return module


def try_draft(
    checker: PolicyChecker, workspace_id: uuid.UUID, rego: str, document: dict
) -> Verdict:
    """A policy's verdict before it is saved; it never reaches the serving OPA."""
    module = checked(checker, workspace_id, rego)
    return verdict_of(checker.evaluate(module.rego, module.package, document))
