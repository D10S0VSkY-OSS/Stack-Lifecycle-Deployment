# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What v2 shows of a terraform state: outputs with secrets masked, and the managed
resources by address and id. Attributes never leave: a state holds secrets that carry
no sensitivity flag (passwords in a provider's attributes, private keys…)."""

from typing import Any, Protocol

from pydantic import BaseModel, Field

MASK = "********"
# The attributes that name a resource in the cloud console, first found wins.
_ID_KEYS = ("id", "arn", "name")


class RemoteState(Protocol):
    def read(self, state_key: str) -> dict | None: ...
    def lock(self, state_key: str) -> dict: ...
    def unlock(self, state_key: str) -> dict: ...


class OutputOut(BaseModel):
    value: Any = Field(description=f"{MASK} when the output is sensitive")
    type: Any = None
    sensitive: bool = False


class OutputsOut(BaseModel):
    outputs: dict[str, OutputOut]


class ResourceOut(BaseModel):
    address: str
    type: str
    name: str
    provider: str
    id: str = Field(description="id, arn or name; empty when sensitive or unknown")


class StateOut(BaseModel):
    """A summary: managed resources (data sources skipped) and masked outputs."""

    resources: list[ResourceOut]
    outputs: dict[str, OutputOut]


class LockOut(BaseModel):
    deployment_id: str
    locked: bool


class ScopeOutputsOut(BaseModel):
    """One deployment's non-sensitive outputs, for form autocomplete."""

    deployment_id: str
    name: str
    stack: str
    outputs: dict[str, Any]


def masked_outputs(state: dict | None) -> dict[str, OutputOut]:
    raw = (state or {}).get("outputs") or {}
    return {key: _output(meta) for key, meta in raw.items()}


def _output(meta) -> OutputOut:
    if not isinstance(meta, dict):
        return OutputOut(value=meta)
    sensitive = bool(meta.get("sensitive"))
    value = MASK if sensitive else meta.get("value")
    return OutputOut(value=value, type=meta.get("type"), sensitive=sensitive)


def plain_outputs(state: dict | None) -> dict[str, Any]:
    """Sensitive ones left out, as v1's autocomplete does."""
    outputs = masked_outputs(state)
    return {key: out.value for key, out in outputs.items() if not out.sensitive}


def summary(state: dict | None) -> StateOut:
    resources = [
        _resource(row, instance)
        for row in (state or {}).get("resources") or []
        if isinstance(row, dict) and row.get("mode") != "data"
        for instance in (row.get("instances") or [{}])
    ]
    return StateOut(resources=resources, outputs=masked_outputs(state))


def _resource(row: dict, instance) -> ResourceOut:
    kind, name = str(row.get("type", "")), str(row.get("name", ""))
    # provider["registry.terraform.io/hashicorp/aws"] -> aws
    provider = str(row.get("provider", "")).split("/")[-1].strip('"]')
    return ResourceOut(
        address=f"{kind}.{name}", type=kind, name=name, provider=provider, id=_id_of(instance)
    )


def _id_of(instance) -> str:
    if not isinstance(instance, dict):
        return ""
    attributes = instance.get("attributes") or {}
    hidden = {_top(path) for path in instance.get("sensitive_attributes") or []}
    found = (attributes.get(k) for k in _ID_KEYS if k not in hidden)
    return next((str(v) for v in found if v), "")


def _top(path) -> str | None:
    """First step of a sensitive path: [{"type": "get_attr", "value": "password"}]."""
    step = path[0] if isinstance(path, list) and path else None
    return step.get("value") if isinstance(step, dict) else None
