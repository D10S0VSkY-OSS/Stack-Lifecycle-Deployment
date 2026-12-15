# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An AWS account opened with its own credentials only (never the API's own).

Keys (and the account's role, assumed with the workspace's ExternalId), or a
token SLD signs for a keyless account. An account with neither would run as
the API's pod role: it is refused instead.
"""

from collections.abc import Callable

import boto3
from botocore import UNSIGNED
from botocore.config import Config

from src.cloud_accounts.domain.providers import KEYLESS, external_id_of, subject_of, uses_pod_role
from src.cloud_accounts.infrastructure.issuer import run_issuer
from src.cloud_accounts.infrastructure.sealing import unseal
from src.cost_recommendations.domain.advice import AccountNotUsable

SESSION_NAME = "sld-cost-recommendations"
Sessions = Callable[..., boto3.Session]


def _temporary(answer: dict) -> dict:
    found = answer["Credentials"]
    return {
        "aws_access_key_id": found["AccessKeyId"],
        "aws_secret_access_key": found["SecretAccessKey"],
        "aws_session_token": found["SessionToken"],
    }


def _keyless(account, sessions: Sessions) -> dict:
    issuer, role_arn = run_issuer(), (account.settings or {}).get("role_arn")
    if issuer is None or not role_arn:
        raise AccountNotUsable("keyless account without an SLD issuer or a role")
    sts = sessions().client("sts", config=Config(signature_version=UNSIGNED))
    token = issuer.token(subject_of(account.workspace_id), seconds=900)
    return _temporary(
        sts.assume_role_with_web_identity(
            RoleArn=role_arn, RoleSessionName=SESSION_NAME, WebIdentityToken=token
        )
    )


def _keyed(account, credentials: dict, sessions: Sessions) -> dict:
    keys = {
        "aws_access_key_id": credentials["access_key_id"],
        "aws_secret_access_key": credentials["secret_access_key"],
    }
    role_arn = (account.settings or {}).get("role_arn")
    if not role_arn:
        return keys
    answer = (
        sessions(**keys)
        .client("sts")
        .assume_role(
            RoleArn=role_arn,
            RoleSessionName=SESSION_NAME,
            ExternalId=external_id_of(account.workspace_id),
        )
    )
    return _temporary(answer)


def open_aws(account, sessions: Sessions = boto3.Session) -> boto3.Session:
    credentials, _ = unseal(account.sealed_secret)
    if uses_pod_role(account.provider, account.mode, account.settings, credentials):
        raise AccountNotUsable("pod-role accounts are never read with the API's own role")
    keys = (
        _keyless(account, sessions)
        if account.mode == KEYLESS
        else _keyed(account, credentials, sessions)
    )
    return sessions(**keys, region_name=account.region or "us-east-1")
