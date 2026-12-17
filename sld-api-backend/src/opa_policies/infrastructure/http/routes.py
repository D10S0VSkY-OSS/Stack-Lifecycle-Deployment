# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""/workspaces/{ws}/opa-policies of /api/v2: Rego policies, their test bench and examples."""

from collections import defaultdict, deque
from time import monotonic
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response, status

from src.opa_policies.application import manage
from src.opa_policies.application.dto import (
    OpaEvaluationIn,
    OpaExampleOut,
    OpaPolicyIn,
    OpaPolicyOut,
    VerdictOut,
)
from src.opa_policies.application.engine_sync import try_draft
from src.opa_policies.domain.examples import EXAMPLES
from src.opa_policies.infrastructure.sql_policies import SqlOpaPolicies
from src.shared_kernel.application.pagination import PageOut, PageQuery
from src.shared_kernel.domain.clock import utc_iso
from src.shared_kernel.domain.errors import NotFoundError
from src.shared_kernel.domain.pagination import Page
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.tenancy.domain.workspace import WorkspaceContext, parse_workspace_id
from src.tenancy.infrastructure.http.context import requires

router = APIRouter(
    prefix="/workspaces/{ws}",
    tags=["OPA policies"],
    responses=error_responses(401, 403, 404, 422, 503),
)
Reader = Annotated[WorkspaceContext, requires("opa-policies:read")]
Writer = Annotated[WorkspaceContext, requires("opa-policies:write")]
PolicyRef = Annotated[str, Path(max_length=40, description="Policy id")]


DRAFTS_PER_MINUTE = 20
_drafts: dict = defaultdict(deque)


def _throttle_drafts(workspace_id) -> None:
    """One workspace cannot keep the shared OPA busy with drafts.
    shortcut: per replica and in memory; move to Redis if replicas multiply."""
    now, seen = monotonic(), _drafts[workspace_id]
    while seen and now - seen[0] > 60:
        seen.popleft()
    if len(seen) >= DRAFTS_PER_MINUTE:
        raise HTTPException(status_code=429, detail="Too many policy evaluations, wait a minute.")
    seen.append(now)


def _engine(request: Request):
    return request.app.state.opa


def _checker(request: Request):
    return request.app.state.opa_checker


def _repo(db, context: WorkspaceContext) -> SqlOpaPolicies:
    return SqlOpaPolicies(db, context.workspace_id)


def _id(policy_id: str):
    parsed = parse_workspace_id(policy_id)
    if parsed is None:
        raise NotFoundError("no such policy")
    return parsed


def _out(row) -> OpaPolicyOut:
    return OpaPolicyOut(
        id=str(row.id),
        name=row.name,
        description=row.description,
        rego=row.rego,
        enabled=row.enabled,
        version=row.version,
        updated_by=row.updated_by,
        updated_at=utc_iso(row.updated_at),
    )


def _actor(context: WorkspaceContext) -> str:
    return str(context.principal.user_id)


@router.get("/opa-policies", operation_id="list_opa_policies", summary="The workspace's policies")
def list_opa_policies(
    context: Reader, db: DbSession, query: Annotated[PageQuery, Query()]
) -> PageOut[OpaPolicyOut]:
    request = query.request()
    page = Page.of(_repo(db, context).page(request), request, key_of=lambda row: row.name)
    return PageOut[OpaPolicyOut](
        items=[_out(row) for row in page.items], next_cursor=page.next_cursor
    )


@router.get("/opa-policies/{policy_id}", operation_id="get_opa_policy", summary="One policy")
def get_opa_policy(policy_id: PolicyRef, context: Reader, db: DbSession) -> OpaPolicyOut:
    return _out(manage.found(_repo(db, context), _id(policy_id)))


@router.post(
    "/opa-policies",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_opa_policy",
    summary="Add a policy; OPA must compile it first",
    responses=error_responses(409),
)
def create_opa_policy(
    body: OpaPolicyIn, request: Request, context: Writer, db: DbSession
) -> OpaPolicyOut:
    row = manage.create(
        _engine(request), _checker(request), _repo(db, context), body, _actor(context)
    )
    return _out(row)


@router.put(
    "/opa-policies/{policy_id}",
    operation_id="update_opa_policy",
    summary="Change a policy; OPA must compile it first",
    responses=error_responses(409),
)
def update_opa_policy(
    policy_id: PolicyRef, body: OpaPolicyIn, request: Request, context: Writer, db: DbSession
) -> OpaPolicyOut:
    repo = _repo(db, context)
    return _out(
        manage.update(
            _engine(request), _checker(request), repo, _id(policy_id), body, _actor(context)
        )
    )


@router.delete(
    "/opa-policies/{policy_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="delete_opa_policy",
    summary="Delete a policy",
)
def delete_opa_policy(
    policy_id: PolicyRef, request: Request, context: Writer, db: DbSession
) -> Response:
    manage.delete(_engine(request), _repo(db, context), _id(policy_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/opa-policy-evaluations",
    operation_id="evaluate_opa_policy",
    summary="Try a draft policy against a sample input; nothing is saved",
)
def evaluate_opa_policy(body: OpaEvaluationIn, request: Request, context: Writer) -> VerdictOut:
    checker = manage.checker_or_refuse(_checker(request))
    _throttle_drafts(context.workspace_id)
    verdict = try_draft(checker, context.workspace_id, body.rego, body.input)
    return VerdictOut(
        allowed=verdict.allowed,
        denies=list(verdict.denies),
        require_plan_json=verdict.require_plan_json,
    )


@router.get(
    "/opa-policy-examples",
    operation_id="list_opa_policy_examples",
    summary="Built-in policies to start from",
)
def list_opa_policy_examples(context: Reader) -> list[OpaExampleOut]:
    return [
        OpaExampleOut(key=key, description=text, rego=rego)
        for key, (text, rego) in EXAMPLES.items()
    ]
