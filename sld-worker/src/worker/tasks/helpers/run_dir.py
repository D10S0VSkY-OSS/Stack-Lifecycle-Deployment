# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Per-run private working directory.

The run dir is a DETERMINISTIC path derived with uuid5 from the deployment identity
seeded with a server SECRET — so every pipeline step recomputes the same directory
with no shared state (no Redis), yet an attacker who knows the deployment identity
but not the secret cannot guess it. Replaces the old guessable
``/tmp/{stack}/{environment}/{squad}/{name}`` path. The dir is created 0700 under
SLD_WORK_DIR (default: the system temp dir).

Note: same-uid readability on a shared worker still needs a per-run sandbox (#1) —
this removes the path *predictability*, not the shared-uid access.
"""

import logging
import os
import shutil
import uuid

from config.api import settings

# Parent dir for run dirs. Defaults to the system temp dir (/tmp) so nothing breaks
# out of the box; point SLD_WORK_DIR at a dedicated volume for production.
_WORK_ROOT = (os.getenv("SLD_WORK_DIR") or "/tmp").rstrip("/") or "/tmp"


# Secret that seeds the deterministic name so the dir stays UNGUESSABLE. Falls back
# across the worker's existing secrets; if none is set the name is still unique per
# deployment but guessable (we warn).
def _coerce(v) -> str:
    if isinstance(v, bytes):
        return v.decode("utf-8", "ignore")
    return str(v or "")


_SECRET = (
    os.getenv("SLD_WORKDIR_SECRET")
    or _coerce(getattr(settings, "SECRET_VAULT", b""))
    or _coerce(getattr(settings, "SECRET_KEY", ""))
)
if not _SECRET:
    logging.warning(
        "run_dir: no secret available to seed the dir name — run dirs are guessable. "
        "Set SLD_WORKDIR_SECRET (or SLD_SECRET_VAULT)."
    )
# A private namespace UUID derived from the secret; uuid5(_NS, identity) is then
# deterministic given the secret and infeasible to reproduce without it.
_NS = uuid.uuid5(uuid.NAMESPACE_URL, f"sld-workdir:{_SECRET}")


def _dirname(identity: str) -> str:
    return "sld-" + uuid.uuid5(_NS, identity).hex


def _path(identity: str) -> str:
    return os.path.join(_WORK_ROOT, _dirname(identity))


def base_dir(identity: str, project_path: str = "") -> str:
    """The deployment's deterministic private dir (created 0700 if missing),
    optionally with the stack's ``project_path`` subdir appended. ``identity`` is
    RepoParams.run_identity: it carries the workspace, so equal names never share it."""
    base = _path(identity)
    if not os.path.isdir(base):
        os.makedirs(base, mode=0o700, exist_ok=True)
        os.chmod(base, 0o700)
    if not project_path:
        return base
    inside = os.path.normpath(os.path.join(base, project_path))
    if not inside.startswith(base + os.sep):
        raise ValueError("the project path leaves the repository")
    return inside


def fresh(identity: str) -> str:
    """Wipe and recreate the run dir (0700). Called at the start of a run (before
    the git clone) so a deterministic path never reuses a previous run's content."""
    base = _path(identity)
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(base, mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    return base


def cleanup(identity: str) -> None:
    """Remove the run dir (called in the task finally)."""
    shutil.rmtree(_path(identity), ignore_errors=True)
