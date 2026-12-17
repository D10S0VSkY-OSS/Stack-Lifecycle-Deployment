# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /workspaces/{ws}/scans (v2)."""

import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.shared_kernel.application.pagination import PageQuery
from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid")


class ScanQuery(PageQuery):
    brief: bool = Field(default=False, description="only the severity counts, no findings")
    target: str | None = Field(default=None, max_length=150, description="only this stack's")


class ScanOut(BaseModel):
    id: str
    provider: str
    scanner: str
    account_id: int | None
    target: str | None
    project_id: str | None
    project: str
    environment: str
    status: str
    fail_count: int
    pass_count: int
    summary: str | None = Field(description="findings JSON, as the scanner wrote it")
    username: str | None
    created_at: str | None

    @classmethod
    def of(cls, row) -> ScanOut:
        return cls(
            id=str(row.id),
            provider=row.provider,
            scanner=row.scanner,
            account_id=row.account_id,
            target=row.target,
            project_id=None if row.project_id is None else str(row.project_id),
            project=row.squad,
            environment=row.environment,
            status=row.status,
            fail_count=row.fail_count or 0,
            pass_count=row.pass_count or 0,
            summary=row.summary,
            username=row.username,
            created_at=None if row.created_at is None else utc_iso(row.created_at),
        )


class IacScanCreate(BaseModel):
    model_config = _STRICT
    scanner: Literal["checkov", "trivy"] | None = Field(
        default=None, description="default: the platform's SLD_DEFAULT_SCANNER"
    )


class AccountScanCreate(BaseModel):
    """A security scan of one binding of a cloud or Kubernetes account (its v1 id)."""

    model_config = _STRICT
    provider: Literal["aws", "gcp", "azure", "kubernetes"]
    binding_id: int = Field(ge=1, description="the binding's legacy id, as v1 names the account")


# Long prose per finding; dropped by `brief` so a large scan fits an assistant's context.
_PROSE = ("risk", "remediation")


def counts_only(summary: str | None) -> str | None:
    """The summary without its findings: a list of scans would carry megabytes of them."""
    try:
        data = json.loads(summary or "")
    except ValueError:
        return summary
    if not isinstance(data, dict):
        return summary
    return json.dumps({k: v for k, v in data.items() if k != "findings"})


def narrow_summary(summary: str | None, severity: str | None, brief: bool) -> str | None:
    """Findings of the given severities (comma separated), without the prose if brief.
    A summary that is not {"findings": [...]} is returned as the scanner wrote it."""
    if not summary or (not severity and not brief):
        return summary
    try:
        data = json.loads(summary)
    except ValueError:
        return summary
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        return summary
    wanted = {s.strip().lower() for s in (severity or "").split(",") if s.strip()}
    findings = [
        {k: v for k, v in f.items() if not (brief and k in _PROSE)}
        for f in data["findings"]
        if isinstance(f, dict) and (not wanted or str(f.get("severity", "")).lower() in wanted)
    ]
    return json.dumps(data | {"findings": findings, "shown": len(findings)})
