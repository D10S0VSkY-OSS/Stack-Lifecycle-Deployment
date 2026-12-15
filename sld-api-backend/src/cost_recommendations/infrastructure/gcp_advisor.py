# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Read-only GCP Active Assist cost recommendations, with the account's keyfile.

Needs `google-cloud-recommender`; without it the account reports that error.
"""

import json
import os

from src.cloud_accounts.infrastructure.sealing import unseal
from src.cost_recommendations.domain.advice import AccountNotUsable

RECOMMENDERS = (
    ("google.compute.instance.IdleResourceRecommender", "idle VMs"),
    ("google.compute.instance.MachineTypeRecommender", "VM right-sizing"),
    ("google.compute.disk.IdleResourceRecommender", "idle disks"),
)
LOCATION = "SLD_RECO_GCP_LOCATION"


def open_gcp(account) -> dict:
    credentials, _ = unseal(account.sealed_secret)
    text = credentials.get("gcloud_keyfile_json")
    if not text:
        raise AccountNotUsable("the account has no keyfile")
    return json.loads(text)


def gcp_recommendations(keyfile: dict) -> dict:
    from google.cloud import recommender_v1  # lazy: optional dependency
    from google.oauth2 import service_account

    client = recommender_v1.RecommenderClient(
        credentials=service_account.Credentials.from_service_account_info(keyfile)
    )
    project, location = keyfile["project_id"], os.getenv(LOCATION) or "us-central1-a"
    rows = []
    for recommender, label in RECOMMENDERS:
        parent = f"projects/{project}/locations/{location}/recommenders/{recommender}"
        for found in client.list_recommendations(parent=parent):
            rows.append({"type": label, "description": found.description})
            if len(rows) >= 50:
                return {"recommendations": rows}
    return {"recommendations": rows}
