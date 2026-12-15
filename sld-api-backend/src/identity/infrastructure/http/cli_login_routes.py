# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""`cs login`: the CLI starts and polls without a credential (declared public, each
throttled per address); a person signed in to the portal reads the code and decides."""

import math
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from src.identity.application import cli_login
from src.identity.application.cli_login import (
    CliDecisionIn,
    CliGrantOut,
    CliPollIn,
    CliPollOut,
    CliStartIn,
    CliStartOut,
)
from src.identity.domain.principal import Principal
from src.identity.infrastructure.cli_grants import SqlCliGrants
from src.identity.infrastructure.http.dependencies import CurrentPrincipal
from src.identity.infrastructure.login_throttle import address_group, client_ip
from src.identity.infrastructure.throttle_counters import CounterFull, Counters, counters_from_env
from src.shared_kernel.domain.errors import ForbiddenError
from src.shared_kernel.infrastructure.http import DbSession, error_responses
from src.users.application.tokens import TokenCreate

router = APIRouter(tags=["CLI sign-in"], responses=error_responses(401, 403, 404, 422, 429))

START_PATH = "/cli/logins"
POLL_PATH = "/cli/logins/token"
PUBLIC = {
    ("POST", START_PATH): "the CLI asks for codes before it has any credential",
    ("POST", POLL_PATH): "the CLI polls with its device code, checked in the handler",
}
WINDOW = 60
LIMITS = {"start": 10, "poll": 30, "decide": 10}


def _counters(request: Request) -> Counters:
    state = request.app.state
    if not hasattr(state, "cli_login_counters"):
        state.cli_login_counters = counters_from_env()
    return state.cli_login_counters


def _admit(counters: Counters, kind: str, who: str) -> None:
    try:
        over = counters.hit(f"cli:{kind}:{who}", WINDOW) > LIMITS[kind]
    except CounterFull:
        over = True
    if over:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many sign-in requests, try again later",
            headers={"Retry-After": str(math.ceil(WINDOW))},
        )


def _a_person(principal: Principal) -> Principal:
    if principal.via_api_key:
        raise ForbiddenError("only a signed-in person approves a CLI", "CLI_NEEDS_A_PERSON")
    return principal


Counter = Annotated[Counters, Depends(_counters)]


@router.post(START_PATH, operation_id="start_cli_login", summary="The CLI asks for codes")
def start_cli_login(
    data: CliStartIn, request: Request, db: DbSession, counters: Counter
) -> CliStartOut:
    ip = client_ip(request)
    _admit(counters, "start", address_group(ip))
    return cli_login.start(SqlCliGrants(db), data.client, ip)


@router.post(POLL_PATH, operation_id="poll_cli_login", summary="The CLI polls for its credential")
def poll_cli_login(
    data: CliPollIn, request: Request, db: DbSession, counters: Counter
) -> CliPollOut:
    _admit(counters, "poll", address_group(client_ip(request)))
    mint = lambda user_id: TokenCreate(user_id).create_access_token()  # noqa: E731
    return cli_login.poll(SqlCliGrants(db), data.device_code, mint)


@router.get("/cli/logins/pending", operation_id="get_cli_login", summary="A pending CLI sign-in")
def get_cli_login(
    principal: CurrentPrincipal,
    db: DbSession,
    counters: Counter,
    user_code: Annotated[str, Query(min_length=8, max_length=20, description="code the CLI shows")],
) -> CliGrantOut:
    _admit(counters, "decide", str(_a_person(principal).user_id))
    return cli_login.describe(SqlCliGrants(db), user_code)


@router.post(
    "/cli/logins/decision",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="decide_cli_login",
    summary="Approve or deny a CLI sign-in with its code",
)
def decide_cli_login(
    data: CliDecisionIn, principal: CurrentPrincipal, db: DbSession, counters: Counter
) -> None:
    _admit(counters, "decide", str(_a_person(principal).user_id))
    cli_login.decide(SqlCliGrants(db), data.user_code, data.approve, principal.user_id)
