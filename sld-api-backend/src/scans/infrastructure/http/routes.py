# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/scans of /api/v2: Account and IaC scan results, and new scans.

A scan is visible where its project is (scans:read). Starting one needs scans:run
where it lands (the account binding's project and environment, or the stack's first
project) and an Idempotency-Key, as every v2 run does.
"""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status
from sqlalchemy.orm import Session

from src.activity_logs.infrastructure.recorder import record
from src.cloud_accounts.infrastructure import v1_accounts
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow
from src.deploy.infrastructure.http.actions import IdempotencyKey
from src.scans.application.dto import (
    AccountScanCreate,
    IacScanCreate,
    ScanOut,
    ScanQuery,
    counts_only,
    narrow_summary,
)
from src.scans.application.run import resolve_scanner, start_account_scan, start_iac_scan
from src.scans.infrastructure.scan_desk import WorkerScanDesk
from src.scans.infrastructure.sql_scans import SqlScans
from src.shared_kernel.application.idempotency import Answer, Slot, fingerprint, once
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.stacks.application import stacks
from src.stacks.infrastructure.sql_stacks import SqlStacks
from src.tenancy.application.guards import found, require
from src.tenancy.domain.workspace import WorkspaceContext
from src.tenancy.infrastructure.http.context import requires_somewhere
from src.tenancy.infrastructure.v1_scope import bind_workspace

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["Scans"],
    responses=error_responses(401, 403, 404, 409, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires_somewhere("scans:read")]
Runner = Annotated[WorkspaceContext, requires_somewhere("scans:run")]
ScanRef = Annotated[str, Path(max_length=20, description="scan id")]
StackRef = Annotated[str, Path(max_length=20, description="stack id")]


def _scans(db: Session, context: WorkspaceContext, permission: str) -> SqlScans:
    return SqlScans(db, context.workspace_id, context.visible_places(permission))


@router.get("/scans", operation_id="list_scans", summary="Scans you can see, newest first")
def list_scans(
    context: Reader, db: DbSession, query: Annotated[ScanQuery, Query()]
) -> PageOut[ScanOut]:
    request = query.request()
    rows = _scans(db, context, "scans:read").page(request.cursor, request.limit, query.target)
    page = Page.of(rows, request, key_of=lambda r: str(r.id))
    items = [ScanOut.of(r) for r in page.items if _readable(context, r)]
    if query.brief:
        items = [i.model_copy(update={"summary": counts_only(i.summary)}) for i in items]
    return PageOut[ScanOut](items=items, next_cursor=page.next_cursor)


def _readable(context: WorkspaceContext, row) -> bool:
    """A binding may reach one environment only: each scan is asked where it ran."""
    return context.allows("scans:read", row.project_id, row.environment_id)


@router.get("/scans/{scan_id}", operation_id="get_scan", summary="One scan and its findings")
def get_scan(
    scan_id: ScanRef,
    context: Reader,
    db: DbSession,
    severity: Annotated[
        str | None, Query(description="only these severities, comma separated: critical,high")
    ] = None,
    brief: Annotated[bool, Query(description="drop each finding's risk and remediation")] = False,
) -> ScanOut:
    row = found(_scans(db, context, "scans:read"), scan_id, "scan")
    if not _readable(context, row):
        raise NotFoundError("no such scan")
    out = ScanOut.of(row)
    return out.model_copy(update={"summary": narrow_summary(out.summary, severity, brief)})


@router.delete(
    "/scans/{scan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_scan",
    summary="Forget a scan result",
)
def delete_scan(scan_id: ScanRef, context: Runner, db: DbSession) -> Response:
    repo = _scans(db, context, "scans:run")
    row = found(repo, scan_id, "scan")
    require(context, "scans:run", row.project_id, row.environment_id)
    repo.delete(row)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _once(request: Request, context, key: str, body, run, recheck) -> ScanOut:
    print_ = fingerprint(request.method, request.url.path, body)
    owner = Slot(context.workspace_id, context.principal.user_id, f"POST {request.url.path}")
    answer = await once(request.app.state.idempotency, owner, key, print_, run, recheck)
    return ScanOut.model_validate(answer.body)


@router.post(
    "/stacks/{stack_id}/scans",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="scan_stack",
    summary="Queue a static IaC scan of a stack's source",
)
async def scan_stack(
    stack_id: StackRef,
    data: IacScanCreate,
    context: Runner,
    db: DbSession,
    request: Request,
    key: IdempotencyKey,
) -> ScanOut:
    def allowed():
        bind_workspace(db, context.workspace_id)  # the scan row is stamped through it
        stack = stacks.found(SqlStacks(db, context.workspace_id), context, stack_id)
        # The row is stamped from the stack's squads, so every project it serves (or the
        # whole workspace, for a stack of every project) must allow the scan.
        for project_id in stack.project_ids or [None]:
            require(context, "scans:run", project_id)
        return stack

    async def run() -> Answer:
        stack = allowed()
        scanner = resolve_scanner(WorkerScanDesk(db), data.scanner)
        row = start_iac_scan(WorkerScanDesk(db), stack, scanner, context.principal.username)
        record(db, context, [row.squad], f"IaC scan of stack {stack.stack_name}")
        return Answer(status.HTTP_202_ACCEPTED, ScanOut.of(row).model_dump())

    return await _once(request, context, key, data.model_dump(), run, allowed)


@router.post(
    "/scans",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="scan_cloud_account",
    summary="Queue a security scan of a cloud or Kubernetes account binding",
)
async def scan_cloud_account(
    data: AccountScanCreate, context: Runner, db: DbSession, request: Request, key: IdempotencyKey
) -> ScanOut:
    def allowed():
        binding = _binding(db, context, data)
        require(context, "scans:run", binding.project_id, binding.environment_id)
        bind_workspace(db, context.workspace_id)  # v1 rows resolve through it
        account = v1_accounts.find(db, data.provider, data.binding_id)
        if account is None:
            raise NotFoundError("no such cloud account binding")
        return account

    async def run() -> Answer:
        account = allowed()
        row = start_account_scan(
            WorkerScanDesk(db), data.provider, account, context.principal.username
        )
        scope = f"{account.squad}/{account.environment}"
        record(db, context, [account.squad], f"Security scan {data.provider} {scope}")
        return Answer(status.HTTP_202_ACCEPTED, ScanOut.of(row).model_dump())

    return await _once(request, context, key, data.model_dump(), run, allowed)


def _binding(db: Session, context: WorkspaceContext, data: AccountScanCreate):
    row = (
        db.query(CloudAccountBindingRow)
        .filter_by(
            workspace_id=context.workspace_id, provider=data.provider, legacy_id=data.binding_id
        )
        .first()
    )
    if row is None or row.environment_id is None:
        raise NotFoundError("no such cloud account binding")
    return row
