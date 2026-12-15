# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The username an SSO sign-in gets: namespaced and derived from the email."""

from src.identity.domain.sso import SSO_USERNAME_PREFIX, canonical_username


def test_canonical_username_is_namespaced_and_deterministic():
    u = canonical_username("Alice@Example.com")
    assert u.startswith(SSO_USERNAME_PREFIX)
    # case-insensitive + stable
    assert u == canonical_username("alice@example.com")


def test_canonical_username_cannot_collide_with_local_accounts():
    # Even an email whose local-part is a privileged local username is namespaced.
    assert canonical_username("admin@evil.com") != "admin"
    assert canonical_username("admin@evil.com").startswith(SSO_USERNAME_PREFIX)
    # distinct emails -> distinct usernames (hash suffix)
    assert canonical_username("admin@a.com") != canonical_username("admin@b.com")
