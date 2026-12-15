# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/clusters. The token never goes out."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
# Kubernetes object names: they end up in API paths, so nothing else gets through.
NAME = r"^[a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?$"
LABEL = r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$"


class ClusterOut(BaseModel):
    id: str
    name: str
    server: str
    created_at: str | None
    updated_at: str | None

    @classmethod
    def of(cls, row) -> ClusterOut:
        return cls(
            id=str(row.id),
            name=row.name,
            server=row.settings.get("server", ""),
            created_at=utc_iso(row.created_at) if row.created_at else None,
            updated_at=utc_iso(row.updated_at) if row.updated_at else None,
        )


class ClusterInfo(BaseModel):
    version: str | None
    platform: str | None
    nodes: int
    namespaces: list[str]


class ResourceRow(BaseModel):
    name: str
    namespace: str | None
    created: str | None
    fields: dict[str, Any]


class ResourceList(BaseModel):
    kind: str
    installed: bool = Field(description="false: the cluster does not serve this kind")
    items: list[ResourceRow]
    truncated: bool


class ScaleIn(BaseModel):
    model_config = _STRICT
    replicas: int = Field(ge=0, le=1000)


class LogsOut(BaseModel):
    text: str
    truncated: bool


class AddonOut(BaseModel):
    key: str
    capability: str
    installed: bool
    kinds: list[str]


class HelmRelease(BaseModel):
    name: str
    namespace: str
    revision: int
    status: str | None
    chart: str | None
    app_version: str | None
    updated: str | None
    deployment: str | None = None  # the SLD deployment that released it, if any


class UsageRow(BaseModel):
    name: str
    namespace: str | None
    cpu: str | None
    memory: str | None


class UsageOut(BaseModel):
    available: bool = Field(description="false: the cluster serves no metrics API")
    nodes: list[UsageRow]
    pods: list[UsageRow]


class ApplyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manifest: str = Field(
        min_length=1, max_length=256 * 1024, description="YAML, one or more documents"
    )
    dry_run: bool = Field(default=True, description="validate on the server, change nothing")


class AppliedObject(BaseModel):
    kind: str
    name: str
    namespace: str | None


class ApplyOut(BaseModel):
    dry_run: bool
    objects: list[AppliedObject]


class ExecIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: str = Field(
        min_length=1, max_length=2000, description="split like a shell line; no shell runs it"
    )
    container: str | None = Field(default=None, pattern=LABEL, max_length=63)


class ExecOut(BaseModel):
    stdout: str
    stderr: str
    exit_code: int | None
    truncated: bool
