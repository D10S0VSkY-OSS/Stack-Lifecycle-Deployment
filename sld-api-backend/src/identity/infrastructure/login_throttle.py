# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Password sign-in limits (port of devportal login_throttle, hardened). Every attempt is
counted before the password is checked, with atomic counters, so concurrent requests
cannot slip past a limit. Nothing sleeps: past a limit the answer is 429 + Retry-After.

- per (account, client IP): 10 attempts that did not end in a sign-in, per 15 minutes;
  a sign-in clears it. An attacker elsewhere cannot lock the owner out with it.
- per client IP (IPv6 by /64): 30 attempts a minute, whatever the accounts.
- per account across every IP: past 50 admitted attempts in 15 minutes, one attempt per
  growing interval (0.25 s more per attempt over, up to 5 s). A distributed guess is
  held to that rate; a refused attempt moves nothing.
- a known device (signed device token from an earlier sign-in, kept by the BFF) skips
  the account-wide rate and has its own 10-attempt budget, so the owner is never
  locked out by guesses from elsewhere. The per-IP cap still applies, and all known
  devices of an account share a ceiling of 200 attempts an hour.

The client IP is the socket peer, or the last hop of SLD_TRUSTED_PROXY_HEADER when the
API sits behind a proxy that sets it (never trust that header without such a proxy).
"""

import ipaddress
import math
import os
from collections.abc import Callable

from fastapi import HTTPException, Request

from src.identity.infrastructure.throttle_counters import (
    CounterFull,
    Counters,
    MemoryCounters,
    counters_from_env,
)

MAX_FAILURES = 10
FAILURE_WINDOW = 15 * 60
MAX_ATTEMPTS_PER_IP = 30
ATTEMPT_WINDOW = 60
ACCOUNT_SOFT_CAP = 50
INTERVAL_STEP_SECONDS = 0.25
MAX_INTERVAL_SECONDS = 5.0
MAX_DEVICE_ATTEMPTS = 200  # every known device of one account together
DEVICE_WINDOW = 3600


class Throttled(Exception):
    def __init__(self, retry_after: float) -> None:
        super().__init__("too many sign-in attempts")
        self.retry_after = retry_after


def address_group(ip: str) -> str:
    """IPv6 per /64: one host usually holds the whole prefix."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 6:
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    return str(address)


def account_interval(attempts: int) -> float:
    over = attempts - ACCOUNT_SOFT_CAP
    return 0.0 if over <= 0 else min(MAX_INTERVAL_SECONDS, INTERVAL_STEP_SECONDS * over)


class LoginThrottle:
    def __init__(self, counters: Counters | None = None) -> None:
        self._counters = counters or MemoryCounters()

    @staticmethod
    def _pair_key(account: str, ip: str, device: str | None = None) -> str:
        source = f"device:{device}" if device else address_group(ip)
        return f"fail:{account.lower()}:{source}"

    def admit(self, account: str, ip: str, device: str | None = None) -> None:
        """Count this attempt; raise Throttled when it is over a limit. A known device
        (device id from a valid device token) skips the account-wide rate and has its
        own budget; refused attempts never move the account counter or its slot."""
        if self._counters.hit(f"ip:{address_group(ip)}", ATTEMPT_WINDOW) > MAX_ATTEMPTS_PER_IP:
            raise Throttled(ATTEMPT_WINDOW)
        if self._counters.hit(self._pair_key(account, ip, device), FAILURE_WINDOW) > MAX_FAILURES:
            raise Throttled(FAILURE_WINDOW)
        if device:
            if (
                self._counters.hit(f"devacct:{account.lower()}", DEVICE_WINDOW)
                > MAX_DEVICE_ATTEMPTS
            ):
                raise Throttled(DEVICE_WINDOW)
            return
        account_key = f"acct:{account.lower()}"
        interval = account_interval(self._counters.count(account_key) + 1)
        wait = self._counters.claim(f"next:{account.lower()}", interval) if interval else 0.0
        if wait > 0:
            raise Throttled(wait)
        self._counters.hit(account_key, FAILURE_WINDOW)

    def succeeded(self, account: str, ip: str, device: str | None = None) -> None:
        self._counters.clear(self._pair_key(account, ip, device))


def client_ip(request: Request) -> str:
    header = os.getenv("SLD_TRUSTED_PROXY_HEADER", "").strip().lower()
    hops = request.headers.get(header, "") if header else ""
    last_hop = hops.split(",")[-1].strip()
    return last_hop or (request.client.host if request.client else "unknown")


def login_throttle(request: Request) -> LoginThrottle:
    """One throttle per app, created on first use."""
    state = request.app.state
    if not hasattr(state, "login_throttle"):
        state.login_throttle = LoginThrottle(counters_from_env())
    return state.login_throttle


def _too_many(retry_after: float) -> HTTPException:
    return HTTPException(
        status_code=429,
        detail="Too many sign-in attempts, try again later",
        headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
    )


def checked_login(
    throttle: LoginThrottle,
    account: str,
    ip: str,
    login: Callable[[], dict],
    device: str | None = None,
) -> dict:
    """Run a password login under the throttle: counted first, 429 when over a limit."""
    try:
        throttle.admit(account, ip, device)
    except Throttled as throttled:
        raise _too_many(throttled.retry_after) from throttled
    except CounterFull as full:  # no room to count: refuse rather than not count
        raise _too_many(ATTEMPT_WINDOW) from full
    token = login()
    throttle.succeeded(account, ip, device)
    return token
