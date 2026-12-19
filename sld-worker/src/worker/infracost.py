# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Plan cost from the Infracost CLI against the operator's own price API.

The plan is read here, in the worker: only product filters travel to the price API.
Best effort, as coin.py: any problem keeps the built-in estimate and says why.
"""

import json
import os
import re
import subprocess
import tempfile
import urllib.parse
from collections import defaultdict
from pathlib import Path

from src.worker.coin import fallback

TIMEOUT = 30  # the CLI alone would retry a dead API for 45 s
_LOCAL = {"localhost", "127.0.0.1", "::1"}
_SERVICE = re.compile(r"[a-z0-9-]*[a-z][a-z0-9-]*")  # no dots, no colons: never an address
_PASSED = ("PATH", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy",
           "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR")  # fmt: skip


class EstimateError(Exception):
    """Its message is shown to people: never a URL, a key or the CLI's own text."""


def endpoint(url: str) -> str:
    """https, or plain http to this machine or to a bare service name (`coin-api`), which
    only an internal network resolves."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    internal = parts.scheme == "http" and (host in _LOCAL or _SERVICE.fullmatch(host))
    if not host or not (parts.scheme == "https" or internal):
        raise EstimateError("the price API URL must be https or an internal service name")
    if parts.query or parts.fragment or parts.username:
        raise EstimateError("the price API URL must be a plain base URL")
    return url.rstrip("/")


def _unpriced(resource: dict) -> bool:
    """A fixed charge the price API does not know: the CLI adds it as 0 and only marks it."""
    return any(
        part.get("priceNotFound") and part.get("monthlyCost") is not None
        for part in resource.get("costComponents") or []
    ) or any(_unpriced(child) for child in resource.get("subresources") or [])


def summary(result: dict) -> dict:
    """The CLI ends well with a total of 0 when the price API fails: its errors decide."""
    projects = result["projects"]
    if not projects or any((p.get("metadata") or {}).get("errors") for p in projects):
        raise EstimateError("the price API did not answer the estimate")
    by_type: dict[str, float] = defaultdict(float)
    unpriced = int(result["summary"].get("totalUnsupportedResources") or 0)
    for project in projects:
        for resource in (project.get("breakdown") or {}).get("resources") or []:
            by_type[resource["resourceType"]] += float(resource.get("monthlyCost") or 0)
            unpriced += _unpriced(resource)
    return {
        "monthly": round(float(result["totalMonthlyCost"]), 2),
        "delta_month": round(float(result.get("diffTotalMonthlyCost") or 0), 2),
        "currency": result["currency"],
        "unpriced_count": unpriced,
        "usage_priced": int(result["summary"].get("totalUsageBasedResources") or 0),
        "breakdown": [
            {"type": t, "monthly": round(m, 2)}
            for t, m in sorted(by_type.items(), key=lambda kv: -kv[1])
            if m
        ],
        "estimator": "price-api",
        "note": "Public list prices. Charges that depend on usage are not included.",
    }


def _run(folder: Path, plans: list[dict], url: str, key: str) -> dict:
    """In its own folder and environment: the job's cloud credentials never reach it."""
    projects = []
    for number, entry in enumerate(plans):
        path = folder / f"{number}.json"
        path.write_text(json.dumps(entry["plan"]))
        projects.append({"path": str(path), "name": entry["project"]})
    # JSON is valid YAML
    (folder / "infracost.yml").write_text(json.dumps({"version": "0.1", "projects": projects}))
    env = {name: os.environ[name] for name in _PASSED if name in os.environ} | {
        "HOME": str(folder),
        "INFRACOST_PRICING_API_ENDPOINT": url,
        "INFRACOST_API_KEY": key,
        "INFRACOST_ENABLE_CLOUD": "false",
        "INFRACOST_PRICING_CACHE_DISABLED": "true",
        "INFRACOST_SKIP_UPDATE_CHECK": "true",
    }
    done = subprocess.run(
        ["/opt/iac/bin/infracost", "breakdown",  # where the image installs it
         "--config-file", "infracost.yml", "--format", "json"],
        cwd=folder, env=env, capture_output=True, stdin=subprocess.DEVNULL,
        text=True, timeout=TIMEOUT, check=True,
    )  # fmt: skip
    return json.loads(done.stdout)


def estimate(config: dict, plans: list[dict], builtin: dict | None, decrypt) -> dict:
    readable = [entry for entry in plans if entry["format"] == "terraform-plan"]
    if not readable:
        return fallback(builtin, "no plan the estimator can read for this engine")
    try:
        url = endpoint(config.get("url", ""))
        with tempfile.TemporaryDirectory(prefix="sld-cost-") as folder:
            return summary(_run(Path(folder), readable, url, decrypt(config["api_key"])))
    except EstimateError as err:
        return fallback(builtin, str(err))
    except Exception as err:  # its message could carry the URL or the plan
        return fallback(builtin, f"cost estimate failed ({type(err).__name__})")
