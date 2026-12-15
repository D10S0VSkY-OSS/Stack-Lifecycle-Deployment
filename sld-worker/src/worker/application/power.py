# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Power a deployment off or on: stop or scale to zero what the state manages, and back.

The state says what exists; each supported type has its adapter (providers/power) and
everything else is reported as unsupported and never touched. Credentials are the
job's own (job_credentials, as for a deploy). Each resource is handled on its own and
the job never raises once something changed: a retry would read the zeros it wrote.
"""

import json
import logging

import boto3

from src.worker.application.run_action import result
from src.worker.application.tool_env import job_credentials, uses_pod_identity
from src.worker.domain.entities.worker import DeployParams
from src.worker.providers import remote_state
from src.worker.providers.power import ADAPTERS
from src.worker.providers.power.resource import Clients, Outcome, Resource
from src.worker.security.aws_endpoint import allowed_endpoint
from src.worker.security.providers_credentials import unsecret

log = logging.getLogger(__name__)
TARGET = {"power_off": "off", "power_on": "on"}


def resources_of(state: dict) -> list[Resource]:
    """Managed instances, addressed as terraform does (the API's power plan matches)."""
    rows = [r for r in state.get("resources") or [] if isinstance(r, dict)]
    managed = [r for r in rows if r.get("mode") != "data"]
    return [_resource(row, inst) for row in managed for inst in row.get("instances") or []]


def _resource(row: dict, instance: dict) -> Resource:
    prefix = f"{row['module']}." if row.get("module") else ""
    address = f"{prefix}{row.get('type')}.{row.get('name')}"
    key = instance.get("index_key")
    address = address if key is None else f"{address}[{json.dumps(key)}]"
    attributes = instance.get("attributes") or {}
    ident = str(attributes.get("id") or attributes.get("arn") or "")
    return Resource(address, str(row.get("type", "")), ident, attributes)


def aws_clients(params: DeployParams, credentials: dict[str, str]) -> Clients:
    """boto3 clients from the job's credentials only, never the worker's own."""
    keys = credentials.get("AWS_ACCESS_KEY_ID")
    if not keys and not uses_pod_identity(params, credentials):
        raise PermissionError("NO_CREDENTIALS: the deployment's cloud account has no AWS keys")
    # shortcut: the pod-identity case uses boto3's default chain, like tool_env does
    session = boto3.session.Session(
        aws_access_key_id=keys or None,
        aws_secret_access_key=credentials.get("AWS_SECRET_ACCESS_KEY") or None,
        aws_session_token=credentials.get("AWS_SESSION_TOKEN") or None,
        region_name=credentials.get("AWS_DEFAULT_REGION") or None,
    )
    endpoint = allowed_endpoint(credentials.get("AWS_ENDPOINT_URL"))
    return lambda service, region: session.client(
        service, region_name=region, endpoint_url=endpoint
    )


def _failure(err: Exception) -> str:
    """A code, never the error's text (it may echo URLs or account details)."""
    if isinstance(err, PermissionError):  # ours: NO_CREDENTIALS, ENDPOINT_NOT_ALLOWED
        return f"failed: {str(err).split(':')[0]}"
    response = getattr(err, "response", None) or {}
    code = response.get("Error", {}).get("Code") if isinstance(response, dict) else None
    return f"failed: {code or type(err).__name__}"


def _act(action: str, clients: Clients, resource: Resource, saved: dict) -> Outcome:
    adapter = ADAPTERS.get(resource.type)
    if adapter is None or _aurora_member(resource):
        return Outcome("unsupported")
    try:
        if action == "power_off":
            return adapter.off(clients, resource)
        return adapter.on(clients, resource, saved.get(resource.address))
    except Exception as err:  # one resource never stops the others
        outcome = Outcome(_failure(err))
        log.warning("power %s of %s %s", action, resource.address, outcome.result)
        return outcome


def _aurora_member(resource: Resource) -> bool:
    """An Aurora instance stops with its cluster, never on its own."""
    return resource.type == "aws_db_instance" and bool(
        resource.attributes.get("cluster_identifier")
    )


def status_of(action: str, outcomes: list[str]) -> str:
    supported = [o for o in outcomes if o != "unsupported"]
    failed = sum(o.startswith("failed") for o in supported)
    if not supported or failed == len(supported):
        return "unknown"
    return "partial" if failed else TARGET[action]


def _lazy_clients(params: DeployParams, credentials: dict[str, str]) -> Clients:
    """Built on first use, so a missing credential fails each resource, not the job."""
    return lambda service, region: aws_clients(params, credentials)(service, region)


def _report(action: str, done: list[tuple[Resource, Outcome]]) -> dict:
    return {
        "status": status_of(action, [outcome.result for _, outcome in done]),
        "resources": [
            {"address": r.address, "type": r.type, "id": r.id, "result": o.result} for r, o in done
        ],
        "saved": {r.address: o.saved for r, o in done if o.saved},
    }


def run_power(params: DeployParams, action: str, progress) -> dict:
    """The job's result: the usual keys plus `power` (status, per resource, saved)."""
    progress("READSTATE", 1, 2)
    resources = resources_of(remote_state.read_state(params.state_key, params.state_token))
    credentials = job_credentials(params) if any(r.type in ADAPTERS for r in resources) else {}
    try:
        progress("POWERING", 2, 2)
        clients = _lazy_clients(params, credentials)
        done = [(r, _act(action, clients, r, params.power_restore)) for r in resources]
    finally:
        unsecret(params.stack_name, params.environment, params.squad, params.name, params.secreto)
    lines = [f"{r.address} ({r.type}): {o.result}" for r, o in done]
    failed = any(o.result.startswith("failed") for _, o in done)
    return result(params, action, int(failed), lines, "") | {"power": _report(action, done)}
