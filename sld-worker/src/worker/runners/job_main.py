# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Entrypoint of a job container: `python -m src.worker.runners.job_main`.

Reads one job document on stdin (runners/job_document.py), runs its steps with no
Redis, no database and no vault key, and answers on stdout.
"""

import json
import os
import sys
from pathlib import Path

from src.worker.application import tool_env
from src.worker.application.jobs import JOBS
from src.worker.application.pipeline import Pipeline
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.saved_plan import SavedPlan
from src.worker.domain.entities.worker import DeployParams
from src.worker.runners.job_document import PROGRESS, REFUSED, RESULT


def _materialise(files: dict[str, str]) -> dict[str, str]:
    """Credential files into the private work dir (0600); env vars point at them."""
    folder = Path(os.getenv("SLD_WORK_DIR", "/work")) / "credentials"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    paths = {}
    for name, content in files.items():
        path = folder / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as handle:
            handle.write(content)
        paths[name] = str(path)
    return paths


def _progress(state: str, step: int, total: int) -> None:
    print(f"{PROGRESS}{state} {step} {total}", flush=True)


def no_gate_here(document: dict) -> None:
    """A job never judges itself: the dispatcher gates (runners/gated_deploy.py)."""
    raise PolicyRefused("POLICY_UNAVAILABLE: the plan gate runs in the dispatcher only")


def _saved_plan(document: dict) -> SavedPlan | None:
    saved = document.get("saved_plan")
    return SavedPlan.from_document(saved) if saved else None


def main() -> int:
    document = json.loads(sys.stdin.readline())
    tool_env.PRESET = document["env"] | _materialise(document["files"])
    params = DeployParams(**document["params"])
    pipeline = Pipeline(params=params, gate=no_gate_here, saved_plan=_saved_plan(document))
    try:
        result = JOBS[document["task"]](pipeline, _progress)
    except PolicyRefused as refused:  # the dispatcher turns it back into a refusal
        print(f"{REFUSED}{refused}", flush=True)
        return 3
    print(f"{RESULT}{json.dumps(result, default=str)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
