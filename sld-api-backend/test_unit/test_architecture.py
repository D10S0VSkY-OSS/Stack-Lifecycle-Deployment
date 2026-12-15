# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The hexagon's dependency rule, read from the source: imports point inwards.

- domain imports no framework, no application and no infrastructure.
- application imports no infrastructure, no web framework, no queue and no HTTP client:
  it declares ports (Protocols) and receives the adapters.

`from sqlalchemy.orm import Session` is tolerated in application, and nothing else of
SQLAlchemy: the flows inherited from v1 pass the session on as an opaque handle, because
the repositories they call commit by themselves and the deploy lock lives in
`Session.info`. New use cases take a repository instead.

PENDING lists the violations still to remove. A new one fails, and so does an entry that
is no longer needed: the list only shrinks.
"""

import ast
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAYERS = ("domain", "application", "infrastructure")
FRAMEWORKS = frozenset(
    {"sqlalchemy", "fastapi", "starlette", "celery", "redis", "requests", "httpx", "boto3"}
)
# Code with no layer folder that does I/O or wires adapters: infrastructure to everybody.
UNLAYERED_INFRASTRUCTURE = (
    "config.celery_config",
    "config.database",
    "src.composition",
    "src.shared.eventing",
    "src.shared.helpers",
    "src.shared.security",
)
TOLERATED = "sqlalchemy.orm.Session"
# Not bounded contexts: shared code and the wiring of the app.
NOT_CONTEXTS = {"shared", "composition"}

# file -> modules it must stop importing
PENDING: dict[str, set[str]] = {}


def _layer(module: str) -> str | None:
    parts = module.split(".")
    if module.startswith(UNLAYERED_INFRASTRUCTURE):
        return "infrastructure"
    return next((part for part in parts[1:] if part in LAYERS), None)


def _imports(tree: ast.AST) -> Iterator[tuple[str, str]]:
    """(module, imported name): everywhere, inside functions and TYPE_CHECKING too."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from ((alias.name, "") for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "imports are absolute"
            yield from ((node.module or "", alias.name) for alias in node.names)


def _forbidden(layer: str, module: str, name: str) -> bool:
    if module.split(".")[0] in FRAMEWORKS:
        return layer == "domain" or f"{module}.{name}" != TOLERATED
    if layer == "domain" and module.split(".")[0] == "config":
        return True
    # `from src.x import infrastructure` hides the layer in the name.
    target = _layer(f"{module}.{name}")
    return target == "infrastructure" or (layer == "domain" and target == "application")


def _violations(layer: str) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in sorted(ROOT.glob(f"src/*/{layer}/**/*.py")):
        tree = ast.parse(path.read_text())
        bad = {module for module, name in _imports(tree) if _forbidden(layer, module, name)}
        if bad:
            found[path.relative_to(ROOT).as_posix()] = bad
    return found


def test_the_domain_depends_on_nothing_outside_it():
    assert _violations("domain") == {}


def test_the_application_depends_on_ports_not_on_adapters():
    found = _violations("application")
    new = {file: bad - PENDING.get(file, set()) for file, bad in found.items()}
    gone = {file: kept - found.get(file, set()) for file, kept in PENDING.items()}
    assert {f: m for f, m in new.items() if m} == {}, "new violation: declare a port instead"
    assert {f: m for f, m in gone.items() if m} == {}, "fixed: drop it from PENDING"


def test_a_context_keeps_its_code_in_the_three_layers():
    files = (path.relative_to(ROOT / "src") for path in ROOT.glob("src/*/**/*.py"))
    loose = {
        path.as_posix()
        for path in files
        if path.parts[0] not in NOT_CONTEXTS and path.parts[1] not in (*LAYERS, "__init__.py")
    }
    assert loose == set()


def test_the_rule_sees_what_it_must_refuse():
    assert _forbidden("application", "src.deploy.infrastructure", "repositories")
    assert _forbidden("application", "src.deploy", "infrastructure")
    assert _forbidden("application", "src.shared.helpers.push_task", "async_deploy")
    assert _forbidden("application", "sqlalchemy", "select")
    assert not _forbidden("application", "sqlalchemy.orm", "Session")
    assert _forbidden("domain", "sqlalchemy.orm", "Session")
    assert _forbidden("domain", "src.deploy.application.dto", "DeploymentOut")
    assert not _forbidden("domain", "src.shared_kernel.domain.errors", "NotFoundError")
