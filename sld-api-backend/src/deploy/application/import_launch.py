# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Brownfield import: a deployment record and an Import job (config + plan, no apply).

The caller has decided who may import where. The apply that binds
state is gated: the deployment requires an approval, and the worker notifies the user.
"""

from src.deploy.application.launch import LaunchFailedError
from src.deploy.application.ports import LaunchDesk
from src.shared.contracts.tasks import DeployParams


async def launch_import(desk: LaunchDesk, deploy, squad: str, user, source) -> dict:  # noqa: C901
    """deploy: v1 ImportCreate shape; source: stored variables of a clone, or None."""
    secreto = await desk.cloud_secrets(deploy.stack_name, deploy.environment, squad)
    stack_data = desk.stack(deploy.stack_name)
    deploy.variables = desk.checked_variables(
        stack_data, deploy.variables, deploy.tfvar_file, source, user
    )
    branch = stack_data.branch if deploy.stack_branch == "" else deploy.stack_branch
    git_repo = stack_data.git_repo
    tf_ver = (getattr(deploy, "tf_version", None) or "").strip() or stack_data.tf_version
    # Default the project path to the stack's: an empty path would run terraform
    # at the monorepo root, where the stack's resources don't exist and
    # -generate-config-out produces (often invalid) config instead of importing
    # into the stack. Same convention as branch/tf_version.
    if not (deploy.project_path or "").strip():
        deploy.project_path = stack_data.project_path or ""
    # Fill missing/blank variables with the stack's defaults (the UI pre-fills the
    # form; an API caller like the agent may only send what it knows). A blank
    # value where the stack has a non-empty default (e.g. range_key_type="" vs
    # default "S") would fail the stack's own validation, so backfill it.
    try:
        stack_vars = (stack_data.var_json or {}).get("variable") or {}
        merged = dict(deploy.variables or {})
        for var_name, meta in stack_vars.items():
            default = meta.get("default") if isinstance(meta, dict) else None
            if default in (None, ""):
                continue
            if var_name not in merged or merged[var_name] in (None, ""):
                merged[var_name] = default
        deploy.variables = merged
    except Exception:
        pass  # never block an import on defaulting; the plan will surface issues
    desk.ensure_free_name(deploy.name, squad, deploy.environment, deploy.stack_name)
    state_key = desk.new_state_key()
    try:
        pipeline_import = desk.send(
            "import",
            DeployParams(
                git_repo=git_repo,
                name=deploy.name,
                stack_name=deploy.stack_name,
                environment=deploy.environment,
                squad=squad,
                branch=branch,
                iac_type=stack_data.iac_type if stack_data.iac_type else "terraform",
                engine_options=stack_data.engine_options or {},
                version=tf_ver,
                variables=deploy.variables,
                secreto=secreto,
                variables_file=deploy.tfvar_file,
                project_path=deploy.project_path,
                user=user.username,
                git_token=desk.git_token(git_repo, squad),
                import_blocks=deploy.import_blocks,
                state_key=state_key,
            ),
        )
        db_deploy = desk.open_deployment(
            state_key=state_key,
            deploy=deploy,
            stack_branch=branch,
            task_id=pipeline_import,
            action="Import",
            squad=squad,
            user_id=user.id,
            username=user.username,
        )
        desk.open_task(
            task_id=pipeline_import,
            task_name=f"{deploy.stack_name}-{squad}-{deploy.environment}-{deploy.name}",
            user_id=user.id,
            deploy_id=db_deploy.id,
            username=user.username,
            squad=squad,
            action="Import",
        )
        # Brownfield import is gated: the apply that binds state needs an
        # Infra-admin approval (reuses SLD's native approval mechanism). The
        # worker notifies the initiator with a link to approve.
        desk.require_approval(db_deploy.id)
        return {"task": pipeline_import, "deploy_id": db_deploy.id}
    except Exception as err:
        if desk.is_refusal(err):  # policy denials (403) and refusals (503) keep their status
            raise
        raise LaunchFailedError(str(err)) from err
