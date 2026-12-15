# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the stack form infers from a repository: its branches and tags, the folders
that hold IaC (engine, pinned version, clouds, Pulumi stacks, a name) and the engine
versions to offer. Reading git is the caller's: these work on what it answers."""

import posixpath
import re

from src.shared_kernel.domain.errors import ValidationFailedError
from src.stacks.application.dto import SourceRefsOut, SourceStackOut, VersionsOut
from src.stacks.application.stack_repo import versions as engine_releases
from src.stacks.domain import iac_markers, tool_versions
from src.stacks.domain.iac_markers import Folder

MAX_TAGS = 200
GIT_REF = re.compile(r"^refs/(heads|tags)/[A-Za-z0-9._/-]{1,255}$")


def refs(rows: list[tuple[str, str]]) -> SourceRefsOut:
    """rows: ls-remote's (name, target); the default branch first in `branches`."""
    rows = [
        (n, t) for n, t in rows if n == "HEAD" or GIT_REF.match(n)
    ]  # only refs the form may send
    head = next((t for n, t in rows if n == "HEAD" and t.startswith("refs/heads/")), "")
    branches = sorted(n.removeprefix("refs/heads/") for n, _ in rows if n.startswith("refs/heads/"))
    tags = sorted(
        (n.removeprefix("refs/tags/") for n, _ in rows if n.startswith("refs/tags/")), reverse=True
    )
    ranked = [b for b in (head.removeprefix("refs/heads/"), "main", "master") if b in branches]
    default = (ranked or branches or [""])[0]
    ordered = [default, *(b for b in branches if b != default)] if default else branches
    return SourceRefsOut(default=default, branches=ordered, tags=tags[:MAX_TAGS])


def checked_ref(ref: str, known: SourceRefsOut) -> str:
    """Only a branch or tag the remote advertised reaches `git clone --branch`."""
    if ref not in (*known.branches, *known.tags):
        raise ValidationFailedError(f"no branch or tag {ref!r} in the repository", "BAD_REF")
    return ref


# Files whose text is read, most telling first; anything else is only listed.
RANKS = (
    (0, lambda n: n in {"terragrunt.hcl", "cdk.json", "ansible.cfg", *iac_markers.PULUMI_PROJECTS}),
    (0, lambda n: n == ".tool-versions" or n.endswith("-version")),
    (1, lambda n: n.endswith((".tf", ".tofu"))),
    (2, lambda n: n.endswith(iac_markers.CFN_SUFFIXES)),
)


def rank(path: str) -> int | None:
    name = posixpath.basename(path)
    return next((r for r, matches in RANKS if matches(name)), None)


def _folders(texts: dict[str, str | None]) -> dict[str, dict[str, str | None]]:
    folders: dict[str, dict[str, str | None]] = {}
    for path, text in texts.items():
        parent, _, name = path.rpartition("/")
        folders.setdefault(parent, {})[name] = text
    return folders


def _pin(engine: str, folder: Folder, read) -> str:
    tf = folder.text_of(lambda n: n.endswith((".tf", ".tofu")))
    found = tool_versions.pinned(engine, folder.path, read)
    tf_pin = tool_versions.required_version(tf) if engine in ("terraform", "tofu") else ""
    return tool_versions.offered(found or tf_pin)


def _stack(folder: Folder, engine: str, read, repo_name: str) -> SourceStackOut:
    clouds = iac_markers.clouds_of(folder, engine)
    terragrunt_tf = _pin("terraform", folder, read) if engine == "terragrunt" else ""
    return SourceStackOut(
        path=folder.path,
        iac_type=engine,
        version=_pin(engine, folder, read),
        tf_version=terragrunt_tf,
        clouds=clouds,
        pulumi_stacks=iac_markers.pulumi_stacks(folder),
        runtime=iac_markers.pulumi_runtime(folder),
        suggested_name=iac_markers.suggested_name(folder.path, clouds, repo_name),
    )


def stacks(texts: dict[str, str | None], repo_name: str) -> list[SourceStackOut]:
    """Every folder whose own files mark an engine, by path."""
    read = lambda path: texts.get(path) or ""  # noqa: E731
    found = []
    for path, files in sorted(_folders(texts).items()):
        folder = Folder(path, files)
        engine = iac_markers.engine_of(folder)
        if engine:
            found.append(_stack(folder, engine, read, repo_name))
    return found


def repo_name(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")


def versions(github, iac_type: str, pin: str) -> VersionsOut:
    """Releases of the engine, newest first, with the pin resolved as the default
    (the newest release when nothing is pinned). Releases are a hint: when GitHub
    refuses, only an exact pin is offered."""
    listed = engine_releases(github, iac_type, "")["versions"]
    chosen = tool_versions.resolve(pin, listed)
    extra = [chosen] if chosen and chosen not in listed else []
    return VersionsOut(default=chosen, versions=[*extra, *listed])


def readme_rank(folder: str):
    """A git_cli rank reading only README.md (any case) directly in `folder`."""
    folder = folder.strip("/")
    wanted = f"{folder}/readme.md" if folder else "readme.md"
    return lambda path: 0 if path.lower() == wanted else None


def readme(texts: dict[str, str | None], folder: str) -> str | None:
    """The README's text; None when absent or over git_cli's blob cap (unread)."""
    matches = readme_rank(folder)
    return next((text for path, text in texts.items() if matches(path) == 0), None)
