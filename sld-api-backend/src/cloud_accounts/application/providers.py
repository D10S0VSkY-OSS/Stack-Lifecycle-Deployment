# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The onboarding cards: each cloud, its fields, and keyless when SLD signs run tokens."""

from src.cloud_accounts.application.dto import KeylessSetup, ProviderOut
from src.cloud_accounts.domain.providers import (
    AWS,
    CREDENTIALS,
    KEYLESS,
    KEYLESS_AUDIENCE,
    PROVIDERS,
    ProviderSpec,
    external_id_of,
    subject_of,
)


def _card(spec: ProviderSpec, workspace_id, issuer_url: str | None) -> ProviderOut:
    keyless = spec.keyless and issuer_url is not None
    setup = (
        KeylessSetup(issuer=issuer_url, audience=KEYLESS_AUDIENCE, subject=subject_of(workspace_id))
        if keyless
        else None
    )
    return ProviderOut(
        key=spec.key,
        modes=[CREDENTIALS, KEYLESS] if keyless else [CREDENTIALS],
        settings=list(spec.settings),
        credentials=list(spec.credentials),
        keyless=setup,
        external_id=external_id_of(workspace_id) if spec.key == AWS else None,
        checkable=spec.checkable,
    )


def provider_cards(workspace_id, issuer_url: str | None) -> list[ProviderOut]:
    return [_card(spec, workspace_id, issuer_url) for spec in PROVIDERS.values()]
