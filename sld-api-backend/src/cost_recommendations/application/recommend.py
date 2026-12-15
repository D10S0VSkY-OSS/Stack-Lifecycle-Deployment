# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Recommendations for every account of the workspace that has an advisor."""

from collections.abc import Callable, Iterable
from types import SimpleNamespace

from src.cost_recommendations.domain.advice import AccountAdvice, AccountNotUsable, Advisor

Opener = Callable[[object], object]
"""account → its own credentials, ready for the advisor; raises AccountNotUsable."""


def _advise(account, open_account: Opener, advisor: Advisor) -> AccountAdvice:
    base = {"account_id": str(account.id), "account_name": account.name}
    try:
        advice = advisor(open_account(account))
    except AccountNotUsable as refused:
        return AccountAdvice(**base, provider=account.provider, error=str(refused))
    except Exception as failed:  # noqa: BLE001  (one cloud failing never hides the others)
        error = f"{type(failed).__name__}: {failed}"[:300]
        return AccountAdvice(**base, provider=account.provider, error=error)
    return AccountAdvice(**base, provider=account.provider, advice=advice)


def usable_accounts(
    accounts: Iterable, bindings_of: Callable[[object], list], allows: Callable[..., bool]
) -> list:
    """The accounts the caller may use (and read costs of) on at least one binding;
    an account bound nowhere needs the right over the whole workspace."""
    return [
        account
        for account in accounts
        if any(
            allows(binding.project_id, binding.environment_id)
            for binding in bindings_of(account.id)
            or [SimpleNamespace(project_id=None, environment_id=None)]
        )
    ]


def recommend(
    accounts: Iterable, openers: dict[str, Opener], advisors: dict[str, Advisor]
) -> list[AccountAdvice]:
    """Accounts of providers with no advisor (azure, custom) are left out."""
    return [
        _advise(account, openers[account.provider], advisors[account.provider])
        for account in accounts
        if account.provider in advisors
    ]
