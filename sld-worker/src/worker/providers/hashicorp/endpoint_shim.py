# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Terragrunt runs terraform (or tofu) where it likes, usually in a copy of the
module under .terragrunt-cache that SLD never sees before the run. So the endpoint
override of aws_endpoints.py cannot be written up front: terragrunt's --tf-path
points at a shim that writes it into the directory terraform is about to run in,
then execs the real binary. Remote sources, generated files and --all units are
all covered, since the shim sees the final module.

The shim carries the checked origin and the run root inline, so the tool's
environment (the tenant's variables) cannot change them; the real binary comes
from SLD_SHIM_REAL_TF, which the engine sets last. Any failure stops the command
(fail-closed). Run as a script with `python -I`: the tenant's working directory is
never on sys.path.
"""

import os
import shlex
import sys
from pathlib import Path

SHIM_NAME = "sld-tf-endpoints"
REAL_TF_ENV = "SLD_SHIM_REAL_TF"
_APP_ROOT = Path(__file__).resolve().parents[4]  # holds the `src` package


def shim_script(run_root: Path, origin: str) -> str:
    values = {"SLD_SHIM_ROOT": str(run_root), "SLD_SHIM_ORIGIN": origin}
    assigned = " ".join(f"{name}={shlex.quote(value)}" for name, value in values.items())
    python, script = shlex.quote(sys.executable), shlex.quote(str(Path(__file__).resolve()))
    return f'#!/bin/sh\nexec /usr/bin/env {assigned} {python} -I {script} "$@"\n'


def write_shim(folder: Path, run_root: Path, origin: str) -> Path:
    """The shim in a worker-owned folder (never the checkout), executable by owner only."""
    from src.worker.security.workspace_files import write_inside

    shim = folder / SHIM_NAME
    write_inside(folder, shim, shim_script(run_root, origin))
    shim.chmod(0o700)
    return shim


def main(argv: list[str]) -> int:
    real = os.environ.pop(REAL_TF_ENV, "")
    root = Path(os.environ.pop("SLD_SHIM_ROOT"))
    origin = os.environ.pop("SLD_SHIM_ORIGIN")
    sys.path.insert(0, str(_APP_ROOT))
    from src.worker.providers.hashicorp.aws_endpoints import write_override

    try:
        write_override(Path.cwd(), root, origin, Path(real).name)
    except Exception as err:  # noqa: BLE001 - no override, no run: it could reach AWS
        print(f"SLD: AWS endpoint override not written ({type(err).__name__})", file=sys.stderr)
        return 1
    os.execv(real, [real, *argv])
    return 1  # unreachable: execv replaces the process


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
