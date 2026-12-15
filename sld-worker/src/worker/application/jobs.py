# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The steps of each IaC job, whatever runs them (the Celery worker inline, or a
throwaway container). `progress(state, step, total)` reports where it is."""

import os
from collections.abc import Callable

from src.worker.application.pipeline import Pipeline
from src.worker.application.power import run_power

Progress = Callable[[str, int, int], None]
PLAN_STAGE, SHOW_STAGE, APPLY_STAGE = "deploy plan stage", "deploy show stage", "deploy apply stage"


def _prepare(p: Pipeline, progress: Progress, total: int) -> None:
    progress("PULLING", 1, total)
    p.download_git_repo()
    progress("LOADBIN", 2, total)
    p.download_binary()
    progress("REMOTECONF", 3, total)
    p.set_remote_state()
    progress("SETVARS", 4, total)
    p.set_tfvars()


def deploy(p: Pipeline, progress: Progress) -> dict:
    _prepare(p, progress, 6)
    # Gated apply of a brownfield import: blocks only while the state manages nothing.
    p.set_import_blocks_unless_managed()
    progress("PLANNING", 5, 6)
    p.execute_plan()
    p.check_policies()  # PolicyRefused stops here, before anything is applied
    progress("APPLYING", 6, 6)
    return p.execute_apply()


def plan_stage(p: Pipeline, progress: Progress) -> dict:
    """Container step 1 of a gated deploy: plan only; the dispatcher judges the result."""
    _prepare(p, progress, 6)
    p.set_import_blocks_unless_managed()
    progress("PLANNING", 5, 6)
    p.execute_plan()
    return p.export_plan()


def show_stage(p: Pipeline, progress: Progress) -> dict:
    """Container step 2: no credentials, no state, no checkout of the repository; the
    plan's JSON from its file and lock-pinned providers only."""
    p.download_binary()
    return p.show_saved_plan()


def apply_stage(p: Pipeline, progress: Progress) -> dict:
    """Container step 3: a fresh checkout applies exactly the judged, hash-checked plan."""
    _prepare(p, lambda *_: None, 6)
    progress("APPLYING", 6, 6)
    return p.apply_saved_plan()


def destroy(p: Pipeline, progress: Progress) -> dict:
    _prepare(p, progress, 5)
    progress("DESTROYING", 5, 5)
    result = p.execute_destroy()
    if result["rc"] != 0:
        raise RuntimeError(result)
    return result


def plan(p: Pipeline, progress: Progress) -> dict:
    _prepare(p, progress, 5)
    p.set_import_blocks_unless_managed()
    progress("PLANNING", 5, 5)
    return p.execute_plan()


def drift(p: Pipeline, progress: Progress) -> dict:
    _prepare(p, progress, 5)
    progress("DRIFTCHECK", 5, 5)
    return p.execute_drift()


def _reconcile(p: Pipeline, progress: Progress, result: dict) -> None:
    """Optional agent reconcile (default off); never breaks the import."""
    try:
        from src.worker.tasks.helpers import reconcile

        if reconcile.enabled() and isinstance(result, dict) and result.get("project_path"):
            progress("RECONCILE", 5, 6)
            params = p.params
            tf_bin = f"/tmp/{params.version}/{params.iac_type}"
            var_file = params.variables_file or f"{params.name}.tfvars.json"
            result["reconcile"] = reconcile.reconcile_run_dir(
                result["project_path"], tf_bin, var_file, params=params
            )
    except Exception:
        pass


def _notify(p: Pipeline) -> None:
    """Ask the initiator to approve the gated apply; never breaks the import."""
    try:
        from src.worker.tasks.helpers.notify import notify_approval

        base = (os.getenv("DASHBOARD_BASE_URL") or "").rstrip("/")
        notify_approval(
            notification_id=f"import-{p.params.task_id}",
            recipient_upn=p.params.user or "",
            title=f"Import listo para aprobar: {p.params.name}",
            body=(
                f"Se ha generado la config y el plan del import '{p.params.name}'. "
                "Revisa el deployment y pulsa 'Approve' para aplicar (requiere Infra-admin)."
            ),
            approve_url=f"{base}/deploys-list" if base else "",
        )
    except Exception:
        pass


def import_(p: Pipeline, progress: Progress) -> dict:
    """Brownfield adoption: import blocks, generated config and a plan; never applies."""
    _prepare(p, progress, 6)
    progress("IMPORTING", 5, 6)
    p.set_import_blocks()
    result = p.execute_import()
    _reconcile(p, progress, result)
    progress("NOTIFY", 6, 6)
    _notify(p)
    return result


JOBS: dict[str, Callable[[Pipeline, Progress], dict]] = {
    "pipeline Deploy": deploy,
    "pipeline Destroy": destroy,
    "pipeline Plan": plan,
    "pipeline Drift": drift,
    "pipeline Import": import_,
    # No checkout, no tool: the state says what exists, boto3 stops or scales it.
    "pipeline PowerOff": lambda p, progress: run_power(p.params, "power_off", progress),
    "pipeline PowerOn": lambda p, progress: run_power(p.params, "power_on", progress),
    # Internal to the container runner (runners/gated_deploy.py), never Celery tasks.
    PLAN_STAGE: plan_stage,
    SHOW_STAGE: show_stage,
    APPLY_STAGE: apply_stage,
}
