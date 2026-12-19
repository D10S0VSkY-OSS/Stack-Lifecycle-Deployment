# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where the modules of a composition come from: the Terraform registry (official
namespaces only) or any repository the API may read with git.

Reading is the caller's: `registry` answers a registry path as JSON (None: not there)
and `texts` is git_cli's tree. A registry module stays a pinned reference; the code of
a git module is copied into the stack, so its review shows everything that will run and
no job needs the token of another repository.
"""

import posixpath
import re
from collections.abc import Callable

import hcl2

from src.shared_kernel.domain.errors import ForbiddenError, NotFoundError, ValidationFailedError
from src.stacks.application.dto import RepoModuleOut
from src.stacks.domain.composition import Module, ModuleInput
from src.stacks.domain.module_catalog import OFFICIAL_NAMESPACES

Registry = Callable[[str], dict | None]
Texts = dict[str, str | None]

ADDRESS = re.compile(r"^[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/[a-z0-9]+$")
FOLDER = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
EXACT = re.compile(r"^[0-9][0-9A-Za-z.+-]*$")
# Not part of a module: they only document or test it.
ASIDE = re.compile(r"(^|/)(\.[^/]+|examples?|tests?|docs)(/|$)")
OUTSIDE = re.compile(r'source\s*=\s*"\.\./')
MAX_FILES, MAX_BYTES, MAX_MODULES = 120, 600_000, 200


def split(source: str) -> tuple[str, str]:
    """(address or repository URL, folder): `//` separates them, as in Terraform."""
    scheme, mark, rest = source.partition("://")
    if not mark:
        scheme, rest = "", source
    base, _, folder = rest.partition("//")
    folder = folder.strip("/")
    if folder and (not FOLDER.match(folder) or ".." in folder.split("/")):
        raise ValidationFailedError("the module's folder is not valid", "BAD_MODULE")
    return scheme + mark + base, folder


def from_registry(source: str) -> bool:
    return "://" not in source


def registry_module(registry: Registry, source: str, version: str) -> Module:
    address, folder = split(source)
    if not ADDRESS.match(address):
        raise ValidationFailedError(
            "a module is namespace/name/provider or an https repository", "BAD_MODULE"
        )
    if address.split("/")[0] not in OFFICIAL_NAMESPACES:
        raise ForbiddenError(
            f"{address} is not an official module; use its https repository instead",
            "NOT_OFFICIAL",
        )
    if version and not EXACT.match(version):
        raise ValidationFailedError("a registry version is exact, like 5.1.0", "BAD_MODULE")
    found = registry(f"/v1/modules/{address}" + (f"/{version}" if version else ""))
    if not found or not found.get("version"):
        raise NotFoundError(f"no module {address} {version}".rstrip())
    part = found.get("root") or {}
    if folder:
        parts = {s.get("path"): s for s in found.get("submodules") or []}
        if folder not in parts:
            raise NotFoundError(f"{address} has no {folder}; it has: {', '.join(sorted(parts))}")
        part = parts[folder]
    return Module(
        source=source,
        version=found["version"],
        official=True,
        description=str(found.get("description") or "")[:300],
        inputs=tuple(
            ModuleInput(
                i["name"],
                str(i.get("type") or "")[:600],
                str(i.get("description") or "")[:300],
                bool(i.get("required")),
            )
            for i in part.get("inputs") or []
        ),
        outputs=tuple(o["name"] for o in part.get("outputs") or []),
    )


def rank(path: str) -> int | None:
    """What git reads: the Terraform first, then what a module may load or explain."""
    if ASIDE.search(path):
        return None
    return 0 if path.endswith(".tf") else 1


def _within(texts: Texts, folder: str) -> Texts:
    prefix = f"{folder}/" if folder else ""
    return {p.removeprefix(prefix): t for p, t in texts.items() if p.startswith(prefix)}


def _interface(own: dict[str, str]) -> tuple[list[ModuleInput], list[str]]:
    """Variables and outputs declared by the .tf files directly in a module's folder."""
    inputs, outputs = [], []
    for path, text in sorted(own.items()):
        try:
            parsed = hcl2.loads(text if text.endswith("\n") else text + "\n")
        except Exception as error:  # the parser's own errors have no common class
            raise ValidationFailedError(f"{path} could not be read", "BAD_MODULE") from error
        for block in parsed.get("variable", []):
            for name, body in block.items():
                kind = str(body.get("type", "")).removeprefix("${").removesuffix("}")
                about = str(body.get("description") or "")[:300]
                inputs.append(ModuleInput(name, kind[:600], about, "default" not in body))
        outputs += [name for block in parsed.get("output", []) for name in block]
    return inputs, outputs


def _own_tf(files: Texts) -> dict[str, str]:
    return {p: t for p, t in files.items() if t and "/" not in p and p.endswith(".tf")}


def repo_module(texts: Texts, source: str, version: str) -> Module:
    _, folder = split(source)
    within = {p: t for p, t in _within(texts, folder).items() if not ASIDE.search(p)}
    files = {p: t for p, t in within.items() if t is not None and "�" not in t}
    own = _own_tf(files)
    if not own:
        raise NotFoundError(f"no Terraform module in {folder or 'the root folder'}")
    if any(not FOLDER.match(p) or ".." in p.split("/") for p in files):
        raise ValidationFailedError("the module has files with odd names", "BAD_MODULE")
    if any(OUTSIDE.search(t) for p, t in files.items() if p in own):
        raise ValidationFailedError(
            "the module uses another folder of its repository (../), so it cannot travel alone",
            "BAD_MODULE",
        )
    if len(files) > MAX_FILES or sum(len(t) for t in files.values()) > MAX_BYTES:
        raise ValidationFailedError("the module is too large to copy", "BAD_MODULE")
    inputs, outputs = _interface(own)
    return Module(
        source=source,
        version=version,
        official=False,
        inputs=tuple(inputs),
        outputs=tuple(outputs),
        description=_about(files),
        files=files,
    )


def _about(files: Texts) -> str:
    """The README's first line of prose."""
    readme = next((t for p, t in files.items() if p.lower() == "readme.md" and t), "")
    lines = (line.strip() for line in readme.splitlines())
    return next((x for x in lines if x and not x.startswith(("#", "!", "[", "<", "|"))), "")[:300]


def repo_modules(texts: Texts, repo_url: str) -> list[RepoModuleOut]:
    """Every folder of a repository that declares Terraform variables or resources."""
    folders = {posixpath.dirname(p) for p in texts if p.endswith(".tf") and not ASIDE.search(p)}
    found = []
    for folder in sorted(folders)[:MAX_MODULES]:
        files = _within(texts, folder)
        try:
            inputs, _ = _interface(_own_tf(files))
        except ValidationFailedError:
            continue  # one broken folder does not hide the others
        found.append(
            RepoModuleOut(
                source=f"{repo_url}//{folder}" if folder else repo_url,
                description=_about({p: t for p, t in files.items() if "/" not in p}),
                required_inputs=[i.name for i in inputs if i.required],
                optional_inputs=len([i for i in inputs if not i.required]),
            )
        )
    return found
