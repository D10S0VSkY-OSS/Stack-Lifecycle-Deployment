# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The CLI's sign-in through the portal: start, decide in the portal, poll."""

from collections.abc import Callable

from pydantic import BaseModel, Field

from src.identity.application.ports import CliGrants
from src.identity.domain import cli_login as rules
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError


class CliStartIn(BaseModel):
    client: str = Field(default="cs", max_length=80, pattern=r"^[\w .@()/+-]{1,80}$")


class CliStartOut(BaseModel):
    device_code: str
    user_code: str
    verification_path: str = Field(description="portal page where the user confirms")
    expires_in: int
    interval: int


class CliPollIn(BaseModel):
    device_code: str = Field(min_length=20, max_length=100)


class CliPollOut(BaseModel):
    status: str = Field(description="pending, slow_down, expired, denied, used or approved")
    access_token: str | None = None
    token_type: str | None = None


class CliDecisionIn(BaseModel):
    user_code: str = Field(min_length=8, max_length=20)
    approve: bool


class CliGrantOut(BaseModel):
    requested_from: str
    created_at: str


VERIFICATION_PATH = "/cli"


def start(grants: CliGrants, client: str, requested_from: str) -> CliStartOut:
    made = rules.new_grant()
    now = utc_now()
    grants.add(
        device_hash=rules.digest(made.device_code),
        user_hash=rules.digest(rules.normalized(made.user_code)),
        client=client,
        requested_from=requested_from[:64],
        expires_at=now + rules.LIFETIME,
    )
    return CliStartOut(
        device_code=made.device_code,
        user_code=made.user_code,
        verification_path=VERIFICATION_PATH,
        expires_in=int(rules.LIFETIME.total_seconds()),
        interval=rules.INTERVAL_SECONDS,
    )


def _pending(grants: CliGrants, user_code: str):
    row = grants.by_user_code(user_code)
    if row is None or row.status != rules.PENDING or utc_now() >= row.expires_at:
        raise NotFoundError("no pending sign-in with that code", "CLI_CODE_UNKNOWN")
    return row


def describe(grants: CliGrants, user_code: str) -> CliGrantOut:
    """What the portal shows before the person decides."""
    row = _pending(grants, user_code)
    # The CLI's own name for itself is not shown: anyone can claim to be anything.
    return CliGrantOut(requested_from=row.requested_from, created_at=row.created_at.isoformat())


def decide(grants: CliGrants, user_code: str, approve: bool, user_id: int) -> None:
    row = _pending(grants, user_code)
    end = rules.APPROVED if approve else rules.DENIED
    if not grants.move(row, rules.PENDING, end, user_id if approve else None):
        raise NotFoundError("no pending sign-in with that code", "CLI_CODE_UNKNOWN")


def poll(grants: CliGrants, device_code: str, mint: Callable[[int], str]) -> CliPollOut:
    row = grants.by_device_code(device_code)
    if row is None:
        raise ValidationFailedError("unknown device code", "CLI_CODE_UNKNOWN")
    now = utc_now()
    answer = rules.poll_answer(row.status, row.expires_at, row.last_poll, now)
    row.last_poll = now
    if answer != "approved":
        grants.save()
        return CliPollOut(status=answer)
    if not grants.claim(row):  # one credential per sign-in, even under a race
        return CliPollOut(status="used")
    return CliPollOut(status=answer, access_token=mint(row.user_id), token_type="bearer")
