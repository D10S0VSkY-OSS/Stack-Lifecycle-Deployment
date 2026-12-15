# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Plan cost from Coin (open FinOps): POST /api/v1/workspaces/{id}/iac/estimates.

Opt-in per platform (the payload's `cost_estimator`). Best effort: any problem keeps
the built-in estimate and says why; a plan never fails because of the estimate.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

TIMEOUT = 30  # Coin's own limit for a plan to arrive
_LOCAL = {"localhost", "127.0.0.1", "::1"}
_WORKSPACE = re.compile(r"^[A-Za-z0-9-]{1,64}$")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key goes to the configured host only, never to wherever it redirects."""

    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def endpoint(url: str, workspace_id: str) -> str:
    """https only (plain http just for a local Coin in development)."""
    parts = urllib.parse.urlsplit(url)
    local = parts.scheme == "http" and parts.hostname in _LOCAL
    if not (parts.scheme == "https" or local) or not parts.hostname:
        raise ValueError("Coin URL must be https")
    if parts.query or parts.fragment or parts.username:
        raise ValueError("Coin URL must be a plain base URL")
    if not _WORKSPACE.match(workspace_id):
        raise ValueError("Coin workspace id is not valid")
    return f"{url.rstrip('/')}/api/v1/workspaces/{workspace_id}/iac/estimates"


def summary(result: dict) -> dict:
    """What SLD keeps of Coin's answer: totals, counts and cost by resource type."""
    by_type: dict[str, float] = defaultdict(float)
    for project in result.get("projects") or []:
        for resource in project.get("resources") or []:
            if isinstance(resource.get("after_month"), (int, float)):
                by_type[resource.get("type", "")] += resource["after_month"]
    breakdown = [
        {"type": t, "monthly": round(m, 2)}
        for t, m in sorted(by_type.items(), key=lambda kv: -kv[1])
        if m
    ]
    return {
        "monthly": round(float(result["after_month"]), 2),
        "delta_month": round(float(result.get("delta_month") or 0), 2),
        "currency": result.get("currency") or "USD",
        "unpriced_count": int(result.get("unpriced_count") or 0),
        "approximate_count": int(result.get("approximate_count") or 0),
        "breakdown": breakdown,
        "estimator": "coin",
        "note": "Public list prices from Coin.",
    }


def fallback(builtin: dict | None, reason: str) -> dict:
    """The built-in estimate (or none) and why Coin's was not used."""
    return {"currency": "USD", **(builtin or {}), "estimator": "builtin", "fallback_reason": reason}


def _reason(err: Exception) -> str:
    # Never the message: it could echo the URL or headers.
    if isinstance(err, urllib.error.HTTPError):
        return f"Coin answered {err.code}"
    if isinstance(err, ValueError):
        return str(err) if str(err).startswith("Coin ") else "Coin answer not readable"
    return f"Coin unreachable ({type(err).__name__})"


def estimate(config: dict, plans: list[dict], label: str, builtin: dict | None, decrypt) -> dict:
    if not plans:
        return fallback(builtin, "no plan Coin can read for this engine")
    try:
        url = endpoint(config.get("url", ""), config.get("workspace_id", ""))
        body = json.dumps({"label": label[:100], "plans": plans}).encode()
        request = urllib.request.Request(url, data=body, method="POST")
        request.add_header("Authorization", f"Bearer {decrypt(config['api_key'])}")
        request.add_header("Content-Type", "application/json")
        with _OPENER.open(request, timeout=TIMEOUT) as response:
            return summary(json.loads(response.read()))
    except Exception as err:
        return fallback(builtin, _reason(err))
