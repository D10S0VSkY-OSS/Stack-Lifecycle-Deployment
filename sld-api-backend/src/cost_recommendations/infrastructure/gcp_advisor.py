# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Read-only GCP Active Assist cost recommendations, with the account's keyfile.

Plain REST calls with google-auth. Recommendations are kept per zone, so the zones
that hold VMs or disks are asked for first; SLD_RECO_GCP_LOCATION fixes one zone.
"""

import ast
import os
from collections.abc import Iterator

from src.cloud_accounts.infrastructure.sealing import unseal
from src.cost_recommendations.domain.advice import AccountNotUsable

RECOMMENDERS = (
    ("google.compute.instance.IdleResourceRecommender", "idle VMs"),
    ("google.compute.instance.MachineTypeRecommender", "VM right-sizing"),
    ("google.compute.disk.IdleResourceRecommender", "idle disks"),
)
LOCATION = "SLD_RECO_GCP_LOCATION"
SCOPE = "https://www.googleapis.com/auth/cloud-platform"
GOOGLE_OAUTH = "https://oauth2.googleapis.com/token"
COMPUTE = "https://compute.googleapis.com/compute/v1"
RECOMMENDER = "https://recommender.googleapis.com/v1"
TIMEOUT = 20
MAX_ROWS = 50


def open_gcp(account) -> dict:
    credentials, _ = unseal(account.sealed_secret)
    text = credentials.get("gcloud_keyfile_json")
    if not text:
        raise AccountNotUsable("the account has no keyfile")
    # Sealed as str(dict), the form the worker reads (cloud_accounts/domain/providers.py).
    return ast.literal_eval(text)


def _session(keyfile: dict):
    from google.auth.transport.requests import AuthorizedSession  # lazy: only in the image
    from google.oauth2 import service_account

    # token_uri is fixed: a stored keyfile never picks the host the API calls.
    return AuthorizedSession(
        service_account.Credentials.from_service_account_info(
            keyfile | {"token_uri": GOOGLE_OAUTH}, scopes=[SCOPE]
        )
    )


def _pages(session, url: str, params: dict) -> Iterator[dict]:
    token = None
    while True:
        asked = params | ({"pageToken": token} if token else {})
        answer = session.get(url, params=asked, timeout=TIMEOUT)
        if answer.status_code != 200:
            raise AccountNotUsable(_refusal(answer))
        page = answer.json()
        yield page
        token = page.get("nextPageToken")
        if not token:
            return


def _refusal(answer) -> str:
    """Google's own message: it names the API to enable or the permission missing."""
    try:
        message = answer.json()["error"]["message"]
    except ValueError, KeyError, TypeError:
        message = "no details"
    return f"Google Cloud answered {answer.status_code}: {message}"[:500]


def _zones(session, project: str) -> list[str]:
    if fixed := os.getenv(LOCATION):
        return [fixed]
    zones = set()
    for kind in ("instances", "disks"):
        url = f"{COMPUTE}/projects/{project}/aggregated/{kind}"
        for page in _pages(session, url, {"returnPartialSuccess": "true"}):
            for scope, found in page.get("items", {}).items():
                if scope.startswith("zones/") and found.get(kind):
                    zones.add(scope.removeprefix("zones/"))
    return sorted(zones)


def gcp_recommendations(keyfile: dict, session_of=_session) -> dict:
    session, project = session_of(keyfile), keyfile["project_id"]
    rows = []
    for zone in _zones(session, project):
        for recommender, label in RECOMMENDERS:
            parent = f"projects/{project}/locations/{zone}/recommenders/{recommender}"
            for page in _pages(session, f"{RECOMMENDER}/{parent}/recommendations", {}):
                for found in page.get("recommendations", []):
                    rows.append({"type": label, "description": found.get("description", "")})
                    if len(rows) >= MAX_ROWS:
                        return {"recommendations": rows}
    return {"recommendations": rows}
