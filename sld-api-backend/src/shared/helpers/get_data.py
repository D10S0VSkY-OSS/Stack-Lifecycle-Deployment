# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import secrets
from functools import wraps

import redis
from croniter import croniter
from fastapi import HTTPException

from config.api import settings
from src.activity_logs.infrastructure import repositories as crud_activity
from src.cloud_accounts.domain.bindings import NoCloudAccountError
from src.cloud_accounts.infrastructure.worker_credentials import worker_secret
from src.deploy.infrastructure import repositories as crud_deploys
from src.identity.infrastructure import v1_access
from src.shared.helpers.task_result import task_result
from src.stacks.infrastructure import repositories as crud_stacks
from src.tenancy.infrastructure.v1_scope import current_workspace
from src.users.infrastructure import repositories as crud_users

r = redis.Redis(
    host=settings.CACHE_SERVER,
    port=6379,
    db=2,
    decode_responses=True,
)


def check_squad_user(squad_owner: list, squad_add: list) -> bool:
    return any(item in squad_owner for item in squad_add)


LESS_ROLES = ["developer", "service", "viewer"]  # anyone who manages users hands these out


def check_role_user(db, role_owner: list, role_add: list) -> bool:
    """role_add: the exact keys the write stores; compared as stored, never aliased."""
    allowed = list(role_owner or []) + v1_access.stored_roles(db, LESS_ROLES)
    return all(item in allowed for item in role_add)


def user_squad_scope(db, user, squad):
    try:
        if user.isdigit():
            user_info = crud_users.get_user_by_id(db=db, id=user)
        else:
            user_info = crud_users.get_user_by_username(db=db, username=user)
        if user_info is None:
            raise ValueError(f"User {user} no exists")
        return bool(set(user_info.squad).intersection(squad))
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


def stack(db, stack_name: str):
    try:
        stack_data = crud_stacks.get_stack_by_name(db=db, stack_name=stack_name)
        if stack_data is None:
            raise Exception("Stack Name Not Found")
        return stack_data
    except Exception as err:
        raise HTTPException(status_code=404, detail=f"{err}")


def deploy(db, deploy_id: int):
    try:
        deploy_data = crud_deploys.get_deploy_by_id(db=db, deploy_id=deploy_id)
        if deploy_data is None:
            raise Exception("Deploy id Not Found")
        return deploy_data
    except Exception as err:
        raise HTTPException(status_code=404, detail=f"{err}")


def check_deploy_exist(db, deploy_name: str, squad: str, env: str, stack: str):
    data_source_check = f"{deploy_name}-{squad}-{env}-{stack}"
    try:
        db_data = crud_deploys.get_deploy_by_name_squad(
            db=db, deploy_name=deploy_name, squad=squad, environment=env
        )
        if db_data is not None:
            data_db_check = (
                f"{db_data.name}-{db_data.squad}-{db_data.environment}-{db_data.stack_name}"
            )
            if data_source_check == data_db_check:
                raise Exception(
                    "The name of the deployment already exists in the current squad and with specified environment"
                )
    except Exception as err:
        raise HTTPException(status_code=409, detail=f"{err}")


def deploy_lock_key(db, state_key: str) -> str:
    """The worker's RepoParams.lock_key: per workspace and deployment, never by name."""
    return f"lock:{current_workspace(db)}:{state_key}"


# Delete only when the lock still holds this request's token (compare-and-delete).
RELEASE_IF_OWNER = (
    "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) end return 0"
)
HELD_LOCKS = "sld_deploy_locks"  # Session.info: lock key -> this request's owner token


def release_deploy_lock(db, state_key: str) -> None:
    """Release the lock only if this request took it and still owns it."""
    key = deploy_lock_key(db, state_key) if state_key else ""
    token = db.info.get(HELD_LOCKS, {}).pop(key, None) if key else None
    if token:
        r.eval(RELEASE_IF_OWNER, 1, key, token)


def check_deploy_task_pending_state(db, state_key: str, task_id=None):
    if task_id:
        result = task_result(task_id)
        if result.state == "REVOKED":
            return True
    key = deploy_lock_key(db, state_key)
    token = secrets.token_hex(16)
    # SET NX: two requests at once cannot both take the lock.
    if not r.set(key, token, nx=True, ex=int(settings.TASK_LOCKED_EXPIRED)):
        raise HTTPException(
            status_code=409,
            detail="Task already exists in pending state waiting to be executed",
        )
    db.info.setdefault(HELD_LOCKS, {})[key] = token  # the session lives one request


def check_providers(stack_name):
    providers_support = settings.PROVIDERS_SUPPORT
    if any(i in stack_name.lower() for i in providers_support):
        return True
    else:
        raise HTTPException(
            status_code=404,
            detail=f"stack name {stack_name.lower()} no content providers support name preffix: {providers_support}",
        )


def activity_log(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        crud_activity.create_activity_log(
            db=kwargs["db"],
            username=kwargs["current_user"].username,
            squad=kwargs["current_user"].squad,
            action=f"Delete User {kwargs['user']}",
        )
        return await func(*args, **kwargs)

    return wrapper


def check_cron_schedule(cron_time: str):
    # An empty/whitespace value means "no schedule" — only a non-empty value is
    # validated as cron (so plan/apply/destroy without scheduling never errors).
    # The dashboard may serialize an unset field as the literal "None"/"null"
    # string, so treat those as "no schedule" too.
    cron_time = (cron_time or "").strip()
    if cron_time.lower() in ("none", "null"):
        cron_time = ""
    if cron_time and not croniter.is_valid(cron_time):
        raise ValueError(f"Cron time is not valid: '{cron_time}' (e.g. '30 7 * * 1-5')")
    # NOTE: the 180-min minimum-interval guard is enforced when a SCHEDULE is
    # created/edited (v2 create_schedule/update_schedule + the schedule UIs), NOT
    # here — this validator runs on every plan/apply/destroy, so enforcing it
    # would wrongly block re-applying a deployment that has a legacy frequent cron.
    return True


def remote_state_headers() -> dict:
    """Auth header for the remote-state service when SLD_REMOTE_STATE_TOKEN is set
    (empty otherwise → legacy open mode). Keeps the API's state reads authorized."""
    import os

    token = (os.getenv("SLD_REMOTE_STATE_TOKEN") or "").strip()
    return {"Authorization": f"Bearer {token}"} if token else {}


def check_not_protected(deploy_data) -> None:
    """Block changing/destroying/deleting a protected deployment. Raises HTTP 409
    so the caller must unprotect it first."""
    from fastapi import HTTPException

    if getattr(deploy_data, "protected", False):
        raise HTTPException(
            status_code=409,
            detail=(
                f"Deployment '{getattr(deploy_data, 'name', '')}' is protected. "
                "Unprotect it before you can change, destroy or delete it."
            ),
        )


def _provider_of(stack_name: str) -> str | None:
    prefixes = (
        ("aws", settings.AWS_PREFIX),
        ("gcp", settings.GCLOUD_PREFIX),
        ("azure", settings.AZURE_PREFIX),
        ("custom", settings.CUSTOM_PREFIX),
        ("ssh", settings.VPS_PREFIX),
        ("kubernetes", settings.KUBE_PREFIX),
        ("vsphere", settings.VSPHERE_PREFIX),
    )
    return next((p for p, names in prefixes if any(i in stack_name.lower() for i in names)), None)


async def check_prefix(db, stack_name: str, environment: str, squad: str):
    """The job's credentials, from the account bound to its project and environment."""
    provider = _provider_of(stack_name)
    if provider is None:
        raise HTTPException(
            status_code=400,
            detail=f"stack name {stack_name.lower()} env {environment} error 404: "
            f"stack name {stack_name.lower()} no content providers support name preffix: "
            f"{settings.PROVIDERS_SUPPORT} ",
        )
    try:
        return worker_secret(db, provider, squad=squad, environment=environment)
    except NoCloudAccountError as err:
        # Refused, never sent elsewhere.
        raise HTTPException(status_code=409, detail=f"{err.message} ({err.code})") from err
    except Exception as err:
        raise HTTPException(
            status_code=400,
            detail=f"stack name {stack_name.lower()} env {environment} error {err}  ",
        ) from err
