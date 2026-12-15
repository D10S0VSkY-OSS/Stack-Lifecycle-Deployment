# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How SLD reaches a cluster: its API server (https only), the CA its certificate must
chain to (pinned, never the system store) and a bearer token. Never a kubeconfig: its
exec and auth-provider plugins run commands."""

import re
from urllib.parse import urlsplit

from cryptography import x509

from src.shared_kernel.domain.errors import ValidationFailedError

MAX_CA_TEXT = 32 * 1024
MAX_CAS = 5
# A bearer token is one header value: no space, no control character.
TOKEN = re.compile(r"[\x21-\x7e]{16,8192}")


def _invalid(why: str) -> ValidationFailedError:
    return ValidationFailedError(why, "CLUSTER_INVALID")


def checked_server(url: str) -> str:
    """https://host[:port] with no path, user or query; returned without a trailing /."""
    parts = urlsplit((url or "").strip())
    try:
        port = parts.port
    except ValueError:
        raise _invalid("the server has a bad port") from None
    clean = parts.scheme == "https" and parts.hostname and not parts.username
    if not clean or parts.path not in ("", "/") or parts.query or parts.fragment:
        raise _invalid("the server must be https://host[:port]")
    host = parts.hostname.lower().rstrip(".")
    shown = f"[{host}]" if ":" in host else host
    return f"https://{shown}" + (f":{port}" if port else "")


def checked_ca(pem: str) -> str:
    """One to five PEM certificates, each one parsed; anything else is refused."""
    text = (pem or "").strip()
    if not text or len(text) > MAX_CA_TEXT:
        raise _invalid("the CA must be PEM certificates")
    try:
        found = x509.load_pem_x509_certificates(text.encode())
    except ValueError:
        raise _invalid("the CA must be PEM certificates") from None
    if not 0 < len(found) <= MAX_CAS:
        raise _invalid(f"the CA takes 1 to {MAX_CAS} certificates")
    return text + "\n"


def checked_token(token: str) -> str:
    value = (token or "").strip()
    if not TOKEN.fullmatch(value):
        raise _invalid("the token must be one printable value, 16 to 8192 characters")
    return value
