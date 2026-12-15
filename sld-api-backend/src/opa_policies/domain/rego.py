# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A workspace's Rego, bound to its own package and checked on OPA's own AST.

Each policy version lives in
`package sld.ws_<workspace hex>.p_<policy hex>_v<version>`, whatever package line
its author wrote: the API rewrites it. Then OPA compiles it (under
a scratch package) and the API walks the compiled AST, where imports and local
rules are already resolved to full `data` refs: every `data` ref must be a
string path under `data.sld.ws_<own hex>`, and no builtin of `http`, `net`,
`io` or `opa`, nor `trace`/`print`, may appear. No regex over the source: what
is judged is what OPA will run. (`opa run` takes no capabilities file.)
"""

import re
import uuid

from src.shared_kernel.domain.errors import ValidationFailedError

PACKAGE_LINE = re.compile(r"^\s*package\s+[^\n]*$", re.MULTILINE)
FORBIDDEN_NAMESPACES = frozenset({"http", "net", "io", "opa"})
FORBIDDEN_CALLS = frozenset({"trace", "print"})


def workspace_package(workspace_id: uuid.UUID) -> str:
    return f"sld.ws_{workspace_id.hex}"


def policy_package(
    workspace_id: uuid.UUID, policy_id: uuid.UUID, prefix: str = "p", version: int | None = None
) -> str:
    """One package per policy version: replicas holding different versions never share
    a module, so a decision never reads a policy text it was not built with."""
    suffix = "" if version is None else f"_v{version}"
    return f"{workspace_package(workspace_id)}.{prefix}_{policy_id.hex}{suffix}"


def bind(package: str, rego: str) -> str:
    """The module as OPA gets it: the author's package line replaced by ours."""
    body = PACKAGE_LINE.sub("", rego, count=1)
    body = re.sub(r"^\s*import\s+rego\.v1\s*$", "", body, flags=re.MULTILINE)
    return f"package {package}\n\nimport rego.v1\n\n{body.strip()}\n"


def _refused(code: str, message: str) -> ValidationFailedError:
    return ValidationFailedError(message, code=code)


def _check_ref(own: list[str], terms: list) -> None:
    head = terms[0] if terms else {}
    name = head.get("value") if head.get("type") == "var" else None
    if name == "data":
        path = [t.get("value") if t.get("type") == "string" else None for t in terms[1:3]]
        if path != own:
            raise _refused(
                "REGO_FOREIGN_DATA", "a policy may only refer to its own workspace's data"
            )
    elif name in FORBIDDEN_NAMESPACES and len(terms) > 1 or name in FORBIDDEN_CALLS:
        raise _refused("REGO_FORBIDDEN_CALL", f"{name} builtins are not available to policies")


def _walk(own: list[str], node) -> None:
    if isinstance(node, list):
        for item in node:
            _walk(own, item)
        return
    if not isinstance(node, dict):
        return
    if node.get("type") == "ref" and isinstance(node.get("value"), list):
        _check_ref(own, node["value"])
        _walk(own, node["value"][1:])
        return
    if node.get("type") == "var" and node.get("value") == "data":
        raise _refused("REGO_FOREIGN_DATA", "a policy may only refer to its own workspace's data")
    for value in node.values():
        _walk(own, value)


def assert_safe_ast(workspace_id: uuid.UUID, ast: dict) -> None:
    """OPA's compiled AST of the module (rules and anything left of imports)."""
    own = ["sld", f"ws_{workspace_id.hex}"]
    _walk(own, {k: v for k, v in ast.items() if k != "package"})
