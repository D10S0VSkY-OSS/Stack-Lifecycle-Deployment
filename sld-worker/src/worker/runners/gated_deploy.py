# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A gated deploy in containers: the dispatcher judges before anything can apply.

A job container cannot reach OPA, and must never hold a deploy it could approve
itself. So, for an engine with a saved plan (terraform, tofu):
1. one container prepares and plans, and returns the plan file (no JSON);
2. the dispatcher hashes the file and admits the lock's providers against its
   allowlist (and its mirror); a container with no cloud credentials, no state
   token and no variables reads it back (`show -json`);
3. the dispatcher asks OPA on that JSON and its own params (version,
   workspace, deployment, actor);
4. only on `ok` a fresh container applies exactly that plan, re-hashed on disk
   and read back to the same JSON.
Engines without a saved plan (terragrunt, pulumi, cdk, cloudformation) are judged
before their one container starts, with no plan: a policy that requires the plan
JSON refuses them.
"""

from collections.abc import Callable
from pathlib import Path

from src.worker.application import provider_allowlist, provider_mirror
from src.worker.application.jobs import APPLY_STAGE, PLAN_STAGE, SHOW_STAGE
from src.worker.application.policy_gate import PolicyRefused, opa_gate, plan_input
from src.worker.application.saved_plan import received, shown
from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.job_runner import Progress
from src.worker.providers.engines import engine_for

DEPLOY = "pipeline Deploy"
# (task, params, progress, extra document fields) -> the job's result
Stage = Callable[[str, DeployParams, Progress, dict], dict]


class StageOutputError(RuntimeError):
    """The plan step's output could not be read (over the limit, cut short)."""


def _read(stage: Stage, task: str, params, progress: Progress, extra: dict) -> dict:
    try:
        return stage(task, params, progress, extra)
    except StageOutputError as error:
        raise PolicyRefused("POLICY_UNAVAILABLE: a plan step's output is unreadable") from error


def without_credentials(params: DeployParams) -> DeployParams:
    """What the read-back step needs: the engine and its version; no secret, no repo."""
    hidden = {
        "secreto": {},
        "state_token": "",
        "cloud_account_id": "",
        "variables": {},
        "git_token": "",
        "project_path": "",  # the bare run dir: the plan and its lock file, nothing else
    }
    return params.model_copy(update=hidden)


def admit_providers(lock_file: str) -> None:
    """PROVIDER_NOT_ALLOWED before the read-back: neither show nor apply starts."""
    settings = provider_allowlist.ProviderTrustSettings()
    allowlist = provider_allowlist.configured(settings)
    if allowlist is None:  # explicitly off, already logged
        return
    providers = provider_allowlist.check_lock(allowlist, lock_file)
    if settings.provider_mirror:
        provider_mirror.verify(Path(settings.provider_mirror), allowlist, providers)


def gated_deploy(stage: Stage, params: DeployParams, progress: Progress) -> dict:
    if not hasattr(engine_for(params.iac_type), "plan_json"):
        opa_gate(plan_input(params, None))
        return stage(DEPLOY, params.model_copy(update={"policy_gate": ""}), progress, {})
    saved = received(_read(stage, PLAN_STAGE, params, progress, {}))
    admit_providers(saved.lock_file)
    document = {"saved_plan": saved.to_document()}
    plan = shown(_read(stage, SHOW_STAGE, without_credentials(params), progress, document))
    opa_gate(plan_input(params, plan))  # PolicyRefused: the apply step never starts
    judged = saved.judged(plan)
    result = stage(APPLY_STAGE, params, progress, {"saved_plan": judged.to_document()})
    judged.confirm_applied(result)  # never only the container's own comparison
    return result
