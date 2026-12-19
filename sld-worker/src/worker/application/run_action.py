# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Run one engine action (plan, apply, destroy, drift, import) in the deploy's run dir."""

import logging
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from src.worker import coin, infracost
from src.worker.application.tool_env import job_credentials, tool_env
from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.engine import Argv, IacEngine, Workspace
from src.worker.domain.services.command import command as run_command
from src.worker.providers import remote_state
from src.worker.security import ssh_target
from src.worker.security.providers_credentials import decrypt, unsecret
from src.worker.tasks.helpers.run_dir import base_dir

log = logging.getLogger(__name__)
Command = Callable[..., tuple[int, list[str]]]


def result(params: DeployParams, action: str, rc: int, output: list[str], work_dir: str) -> dict:
    """The keys the API and dashboard have always read."""
    return {
        "command": action,
        "deploy": params.name,
        "squad": params.squad,
        "stack_name": params.stack_name,
        "environment": params.environment,
        "rc": rc,
        "tfvars_files": params.variables_file,
        "remote_state": remote_state.state_url(params.state_key),
        "project_path": work_dir,
        "stdout": output,
    }


def _run_all(argvs: list[Argv], channel: str, work_dir: str, env: dict, command: Command):
    """Run in order and stop at the first failure (a failed init must not hide behind
    the follow-on error of the next command)."""
    rc, output = 0, []
    for argv in argvs:
        rc, lines = command(argv, channel=channel, cwd=work_dir, env=env)
        output += lines
        if rc != 0:
            break
    return rc, output


def _publish_outputs(engine, params, workspace, env) -> list[str]:
    """Store outputs SLD cannot read from a state; never fails the deploy."""
    try:
        outputs = engine.outputs(params, workspace, env)
        if outputs is None:
            return []
        remote_state.publish_outputs(params.state_key, params.iac_type, outputs, params.state_token)
        return [f"Published {len(outputs)} outputs"]
    except Exception as err:
        log.warning("Outputs of %s not published: %s", params.state_key, err)
        return [f"Warning: outputs not published ({type(err).__name__}: {err})"]


def _reports(engine, action, rc, params, workspace) -> dict:
    """Extra result keys: the drift verdict and the plan's cost estimate."""
    extra: dict = {}
    if action == "drift":
        extra["drift"] = rc == 2  # -detailed-exitcode: 0 in sync, 2 drift
    if action == "plan" and rc == 0:
        try:  # best effort: a cost hiccup never affects the deploy
            cost = _estimate(engine, params, workspace)
            if cost is not None:
                extra["cost"] = cost
        except Exception:
            pass
    return extra


def _estimate(engine, params: DeployParams, workspace: Workspace) -> dict | None:
    """The built-in price book, or the estimator the platform chose."""
    builtin = engine.estimate_cost(params, workspace)
    if not params.cost_estimator:
        return builtin
    plans = engine.estimate_inputs(params, workspace)
    if params.cost_estimator.get("kind") == "price-api":
        return infracost.estimate(params.cost_estimator, plans, builtin, decrypt)
    return coin.estimate(params.cost_estimator, plans, params.name, builtin, decrypt)


def run_action(
    engine: IacEngine, params: DeployParams, action: str, binaries: Path,
    command: Command | None = None,
) -> dict:  # fmt: skip
    """Return the result dict; rc != 0 means failure (drift: rc 2 means drift)."""
    if action not in engine.actions:
        message = f"{engine.name} does not support {action}; it supports {sorted(engine.actions)}"
        return result(params, action, 1, [message], "")
    work_dir, output = "", []
    scratch = Path(tempfile.mkdtemp(prefix="sld-outputs-"))
    try:
        work_dir = base_dir(params.run_identity, params.project_path or "")
        credentials = job_credentials(params)  # never left in the worker's os.environ
        root = Path(base_dir(params.run_identity))
        workspace = Workspace(Path(work_dir), binaries, scratch / "outputs.json", root)
        write_endpoints = getattr(engine, "write_endpoints", None)  # terraform family only
        if write_endpoints:
            write_endpoints(workspace, credentials)
        env = tool_env(params, credentials) | engine.extra_env(params, workspace)
        endpoint_env = getattr(engine, "endpoint_env", None)  # SDK-driven engines only
        if endpoint_env:
            env = endpoint_env(env)
        argvs = engine.commands(action, params, workspace)
        run = command or run_command
        rc, output = _run_all(argvs, params.task_id or "", work_dir, env, run)
        if action in ("apply", "destroy") and rc == 0:
            output += _publish_outputs(engine, params, workspace, env)
        extra = _reports(engine, action, rc, params, workspace)
        return result(params, action, rc, output, work_dir) | extra
    except Exception as err:
        log.exception("%s %s failed for %s", engine.name, action, params.state_key)
        return result(params, action, 1, [*output, f"{type(err).__name__}: {err}"], work_dir)
    finally:
        unsecret(params.stack_name, params.environment, params.squad, params.name, params.secreto)
        ssh_target.forget(Path(base_dir(params.run_identity)))
        shutil.rmtree(scratch, ignore_errors=True)
