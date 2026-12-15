# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Entra issuer and verified-email rules, algorithm pinning and the login throttle."""

import jwt
import pytest
from fastapi import HTTPException

from src.identity.domain.return_path import safe_return_path
from src.identity.domain.sso import SsoRefusedError
from src.identity.infrastructure.login_throttle import (
    ACCOUNT_SOFT_CAP,
    ATTEMPT_WINDOW,
    FAILURE_WINDOW,
    INTERVAL_STEP_SECONDS,
    MAX_ATTEMPTS_PER_IP,
    MAX_DEVICE_ATTEMPTS,
    MAX_FAILURES,
    MAX_INTERVAL_SECONDS,
    LoginThrottle,
    checked_login,
    client_ip,
)
from src.identity.infrastructure.oauth.providers import (
    SsoSettings,
    _entra_issuer,
    _entra_verified,
    configured_providers,
    google_provider,
)
from src.identity.infrastructure.throttle_counters import MemoryCounters, RedisCounters
from test_unit.fake_idp import FakeIdp

TID = "11111111-2222-3333-4444-555555555555"
OTHER = "99999999-2222-3333-4444-555555555555"
ENTRA = "https://login.microsoftonline.com"


def test_multi_tenant_entra_takes_the_tokens_own_tenant():
    expected = _entra_issuer("organizations")
    assert expected({"tid": TID}) == f"{ENTRA}/{TID}/v2.0"
    assert expected({"tid": "not-a-guid"}) is None
    assert expected({}) is None


def test_pinned_entra_accepts_only_its_tenant():
    expected = _entra_issuer(TID)
    assert expected({"tid": TID}) == f"{ENTRA}/{TID}/v2.0"
    assert expected({"tid": OTHER}) is None


def test_entra_email_needs_a_verification_claim():
    assert not _entra_verified({"email": "a@b.c"})
    assert _entra_verified({"xms_edov": True}) and _entra_verified({"email_verified": True})


def test_providers_only_when_fully_configured():
    assert configured_providers(SsoSettings(google_client_id="x")) == {}
    entra_only = SsoSettings(
        web_url="https://sld.test", entra_tenant_id=TID, entra_client_id="c",
        entra_client_secret="s",
    )  # fmt: skip
    assert list(configured_providers(entra_only)) == ["entra"]
    with pytest.raises(RuntimeError):
        configured_providers(SsoSettings(google_client_id="x", google_client_secret="s"))


@pytest.mark.parametrize("alg", ["HS256", "none"])
def test_only_rs256_tokens_are_accepted(alg):
    idp = FakeIdp()
    provider = google_provider("client-1", "s", idp.transport())
    claims = {"iss": "https://accounts.google.com", "aud": "client-1", "sub": "x"}
    key = "client-1-secret-shared-0123456789abcdef" if alg == "HS256" else None
    token = jwt.encode(claims, key, algorithm=alg, headers={"kid": "fake-key-1"})
    with pytest.raises(SsoRefusedError):
        provider.identity(token, "n")


def _wrong():
    raise HTTPException(status_code=403)


def _fail(throttle, account, ip, times):
    for _ in range(times):
        with pytest.raises(HTTPException):
            checked_login(throttle, account, ip, _wrong)


def test_failures_block_the_pair_only_and_expire():
    now = [0.0]
    throttle = LoginThrottle(MemoryCounters(clock=lambda: now[0]))
    for minute in range(MAX_FAILURES):  # spread out: the per-IP budget is not the reason
        now[0] = minute * 61.0
        _fail(throttle, "Ana", "10.0.0.9", 1)
    with pytest.raises(HTTPException) as blocked:
        checked_login(throttle, "ana", "10.0.0.9", lambda: {"ok": 1})
    assert blocked.value.status_code == 429
    # The owner, from another address, is not locked out by the attacker.
    assert checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}) == {"ok": 1}
    now[0] += FAILURE_WINDOW + 1
    assert checked_login(throttle, "ana", "10.0.0.9", lambda: {"ok": 1}) == {"ok": 1}


def test_one_address_gets_thirty_attempts_a_minute():
    now = [0.0]
    throttle = LoginThrottle(MemoryCounters(clock=lambda: now[0]))
    for n in range(MAX_ATTEMPTS_PER_IP):
        checked_login(throttle, f"user{n}", "10.0.0.9", lambda: {"ok": 1})
    with pytest.raises(HTTPException) as blocked:
        checked_login(throttle, "someone", "10.0.0.9", lambda: {"ok": 1})
    assert blocked.value.status_code == 429
    now[0] += ATTEMPT_WINDOW + 1
    assert checked_login(throttle, "someone", "10.0.0.9", lambda: {"ok": 1}) == {"ok": 1}


def test_a_full_memory_refuses_new_keys_and_keeps_live_counters():
    counters = MemoryCounters(clock=lambda: 0.0, limit=6)
    throttle = LoginThrottle(counters)
    _fail(throttle, "ana", "ip1", 1)  # ip:ip1 + fail:ana:ip1 + acct:ana
    _fail(throttle, "made-up", "ip2", 1)  # the map is full now
    with pytest.raises(HTTPException) as refused:
        checked_login(throttle, "another", "ip3", lambda: {"ok": 1})
    assert refused.value.status_code == 429  # fail closed for a new key
    assert counters.count("fail:ana:ip1") == 1  # never evicted while live


class _BrokenRedis:
    def pipeline(self):
        raise ConnectionError("down")

    def get(self, key):
        raise ConnectionError("down")

    def delete(self, key):
        raise ConnectionError("down")


def test_redis_down_still_counts():
    throttle = LoginThrottle(RedisCounters(_BrokenRedis(), MemoryCounters(clock=lambda: 0.0)))
    _fail(throttle, "ana", "ip1", MAX_FAILURES)
    with pytest.raises(HTTPException):
        checked_login(throttle, "ana", "ip1", lambda: {"ok": 1})


def test_client_ip_trusts_the_proxy_header_only_when_configured(monkeypatch):
    from starlette.requests import Request

    scope = {
        "type": "http", "headers": [(b"x-forwarded-for", b"1.1.1.1, 203.0.113.7")],
        "client": ("10.0.0.2", 1234),
    }  # fmt: skip
    assert client_ip(Request(scope)) == "10.0.0.2"
    monkeypatch.setenv("SLD_TRUSTED_PROXY_HEADER", "X-Forwarded-For")
    assert client_ip(Request(scope)) == "203.0.113.7"


@pytest.mark.parametrize(
    "unsafe",
    [
        "//evil.test", "/\\evil.test", "/\tevil", "/\t/evil.test", "/\r\n/evil",
        "/%2f%2fevil.test", "/%2F/evil", "/%5cevil", "https://evil.test", "javascript:x",
        "///evil.test", "/ok\x00", "/caf\u00e9", "", "evil", "/%09/evil",
    ],
)  # fmt: skip
def test_unsafe_return_paths_go_home(unsafe):
    assert safe_return_path(unsafe) == "/"


@pytest.mark.parametrize("safe", ["/", "/stacks", "/w/acme/deploys?tab=1#x", "/a%20b"])
def test_local_paths_are_kept(safe):
    assert safe_return_path(safe) == safe


def test_a_distributed_guess_is_held_to_a_rate_and_the_owner_still_gets_in():
    now = [0.0]
    throttle = LoginThrottle(MemoryCounters(clock=lambda: now[0]))
    for n in range(ACCOUNT_SOFT_CAP):  # one failure from each of many addresses
        _fail(throttle, "ana", f"198.51.100.{n}", 1)
    # Past the cap: one attempt per interval, from any address...
    assert checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}) == {"ok": 1}
    with pytest.raises(HTTPException) as held:
        checked_login(throttle, "ana", "203.0.113.9", lambda: {"ok": 1})
    assert held.value.status_code == 429 and held.value.headers["Retry-After"] == "1"
    # ...and the owner gets the next slot once the interval has passed.
    now[0] += MAX_INTERVAL_SECONDS
    assert checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}) == {"ok": 1}


def test_concurrent_attempts_do_not_exceed_the_rate():
    from concurrent.futures import ThreadPoolExecutor

    throttle = LoginThrottle(MemoryCounters(clock=lambda: 0.0))
    for n in range(ACCOUNT_SOFT_CAP):
        _fail(throttle, "ana", f"198.51.100.{n}", 1)

    def attempt(n: int) -> int:
        try:
            checked_login(throttle, "ana", f"203.0.113.{n}", lambda: {"ok": 1})
            return 200
        except HTTPException as refused:
            return refused.status_code

    with ThreadPoolExecutor(max_workers=16) as pool:
        answers = list(pool.map(attempt, range(64)))
    assert answers.count(200) == 1 and answers.count(429) == 63


def test_ipv6_addresses_of_one_prefix_share_a_budget():
    throttle = LoginThrottle(MemoryCounters(clock=lambda: 0.0))
    for n in range(MAX_ATTEMPTS_PER_IP):
        checked_login(throttle, f"u{n}", f"2001:db8:1:2::{n + 1:x}", lambda: {"ok": 1})
    with pytest.raises(HTTPException):
        checked_login(throttle, "x", "2001:db8:1:2:ffff::1", lambda: {"ok": 1})
    assert checked_login(throttle, "x", "2001:db8:1:3::1", lambda: {"ok": 1}) == {"ok": 1}


def test_refused_attempts_do_not_move_the_account_rate():
    now = [0.0]
    counters = MemoryCounters(clock=lambda: now[0])
    throttle = LoginThrottle(counters)
    for n in range(ACCOUNT_SOFT_CAP + 1):
        _fail(throttle, "ana", f"198.51.100.{n}", 1)
    admitted = counters.count("acct:ana")
    for n in range(20):  # all refused: the slot is taken
        _fail(throttle, "ana", f"203.0.113.{n}", 1)
    assert counters.count("acct:ana") == admitted
    now[0] += INTERVAL_STEP_SECONDS * 2  # the next interval, not a longer one
    assert checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}) == {"ok": 1}


def test_a_known_device_skips_the_account_rate_but_keeps_its_own_budget():
    throttle = LoginThrottle(MemoryCounters(clock=lambda: 0.0))
    for n in range(ACCOUNT_SOFT_CAP + 1):
        _fail(throttle, "ana", f"198.51.100.{n}", 1)
    with pytest.raises(HTTPException):  # the account-wide rate holds strangers
        checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1})
    ok = checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}, device="laptop")
    assert ok == {"ok": 1}
    for _ in range(MAX_FAILURES):
        with pytest.raises(HTTPException) as wrong:
            checked_login(throttle, "ana", "192.0.2.2", _wrong, device="laptop")
        assert wrong.value.status_code == 403
    with pytest.raises(HTTPException) as spent:
        checked_login(throttle, "ana", "192.0.2.3", lambda: {"ok": 1}, device="laptop")
    assert spent.value.status_code == 429


def test_device_tokens_are_bound_to_account_key_time_and_password():
    from src.identity.infrastructure import device_tokens as dt

    key = "k" * 32
    stamp = dt.credential_stamp(key, "$2b$12$hash-one")
    token = dt.issue(key, "Ana", stamp, now=0)
    assert dt.device_of(key, token, "ana", stamp, now=1)
    assert dt.device_of(key, token, "bob", stamp, now=1) is None
    assert dt.device_of("x" * 32, token, "ana", stamp, now=1) is None
    assert dt.device_of(key, token, "ana", stamp, now=dt.DEVICE_TTL_SECONDS + 1) is None
    assert dt.device_of(key, token[:-2] + "AA", "ana", stamp, now=1) is None
    assert dt.device_of(key, "garbage", "ana", stamp) is None
    # A password change or reset revokes every device token issued before it.
    new_stamp = dt.credential_stamp(key, "$2b$12$hash-two")
    assert dt.device_of(key, token, "ana", new_stamp, now=1) is None
    assert dt.device_of(key, token, "ana", None, now=1) is None


def test_known_devices_share_an_account_ceiling():
    throttle = LoginThrottle(MemoryCounters(clock=lambda: 0.0))
    for n in range(MAX_DEVICE_ATTEMPTS):  # many devices, many addresses
        ip, device = f"10.{n // 200}.{n % 200}.1", f"device-{n}"
        checked_login(throttle, "ana", ip, lambda: {"ok": 1}, device=device)
    with pytest.raises(HTTPException) as capped:
        checked_login(throttle, "ana", "192.0.2.1", lambda: {"ok": 1}, device="laptop")
    assert capped.value.status_code == 429


class _ScriptedRedis:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def eval(self, script, numkeys, key, millis):
        self.calls.append((key, millis))
        return self.answer


def test_redis_claim_is_one_script_call():
    taken = RedisCounters(_ScriptedRedis(1500))
    assert taken.claim("next:ana", 2.0) == 1.5
    free = _ScriptedRedis(0)
    assert RedisCounters(free).claim("next:ana", 2.0) == 0.0
    assert free.calls == [("sld:login:next:ana", 2000)]
