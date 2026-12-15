# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a job container reads on stdin, and the lines it answers on stdout.

stdin: {"task", "params" (no secreto), "env" (resolved credentials), "files"
(credential files: env var -> content), "saved_plan"?
(the apply step of a gated deploy, application/saved_plan.py)}. Never argv or `-e`: those show in
`docker inspect` and `ps`. stdout: `SLD_LOG <line>`, `SLD_PROGRESS <state> <n> <of>`,
and one final `SLD_RESULT <json>`; anything else is the tool's noise.
"""

import json
import os

from src.worker.application.tool_env import job_credentials
from src.worker.domain.entities.worker import DeployParams
from src.worker.security.ssh_target import KEY_FILE, KNOWN_HOSTS
from src.worker.tasks.helpers import run_dir

LOG, PROGRESS, RESULT = "SLD_LOG ", "SLD_PROGRESS ", "SLD_RESULT "
# A job refused its own step (a tampered plan): `SLD_REFUSED <reason>`, then exit.
REFUSED = "SLD_REFUSED "


def written_files(params: DeployParams, under: str) -> dict[str, str]:
    """The only files secret() writes for a job (env var -> exact path). A path any
    other way (a tenant's extra variable naming a file) is never read here."""
    name = f"gcp_{params.environment}_{params.stack_name}_{params.name}.json"
    key, known_hosts = os.path.join(under, KEY_FILE), os.path.join(under, KNOWN_HOSTS)
    return {
        "GOOGLE_CLOUD_KEYFILE_JSON": os.path.join(under, name),
        "SLD_SSH_KEY_FILE": key,
        "TF_VAR_sld_ssh_private_key_file": key,
        "SLD_SSH_KNOWN_HOSTS": known_hosts,
    }


def _safe(path: str, under: str) -> bool:
    real = os.path.realpath(path)
    inside = os.path.commonpath([real, os.path.realpath(under)]) == os.path.realpath(under)
    return inside and not os.path.islink(path) and os.path.isfile(path)


def _split_files(credentials: dict[str, str], expected: dict[str, str], under: str):
    """Files secret() wrote travel as content; every other value stays a plain value."""
    env, files = {}, {}
    for name, value in credentials.items():
        if expected.get(name) == value and _safe(value, under):
            with open(value) as handle:
                files[name] = handle.read()
        else:
            env[name] = value
    return env, files


def job_document(task: str, params: DeployParams, extra: dict | None = None) -> bytes:
    """Resolves the credentials here, in the dispatcher, then drops its scratch dir."""
    try:
        credentials = job_credentials(params)
        under = run_dir.base_dir(params.run_identity)
        env, files = _split_files(credentials, written_files(params, under), under)
    finally:
        run_dir.cleanup(params.run_identity)
    return _document(task, params, env, files, extra)


def _document(task, params: DeployParams, env: dict, files: dict, extra: dict | None) -> bytes:
    payload = params.model_dump() | {"secreto": {}}
    document = {"task": task, "params": payload, "env": env, "files": files}
    return json.dumps(document | (extra or {})).encode()


def offline_document(task: str, params: DeployParams, extra: dict | None = None) -> bytes:
    """No credentials resolved and none sent: the plan read-back step."""
    return _document(task, params, {}, {}, extra)
