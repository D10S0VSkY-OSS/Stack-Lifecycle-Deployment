# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Does an account's credentials open its cloud? One read-only call per provider:
AWS sts:GetCallerIdentity, Azure and GCP an OAuth token. Nothing is created.

The verdict is the task result, {"status": "ready" | "no_access", "reason"}; the API
writes it on the account. The payload is the same `secreto` a job gets.
"""

import ast
import base64
import json
import os
import re
import time
from collections.abc import Callable

import boto3
import requests
from botocore.exceptions import BotoCoreError, ClientError
from cryptography.fernet import InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from src.worker.application.ssh_check import check_ssh
from src.worker.security.providers_credentials import assume_role_args, decrypt

READY, NO_ACCESS = "ready", "no_access"
# Fixed authorities: nothing a tenant writes ever picks the host the worker calls.
AZURE_LOGIN = "https://login.microsoftonline.com"
AZURE_SCOPE = "https://management.azure.com/.default"
GCP_TOKEN_URL = "https://oauth2.googleapis.com/token"
GCP_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
TIMEOUT = 15
MAX_KEYFILE = 64 * 1024
AZURE_TENANT = re.compile(r"^[0-9a-fA-F-]{36}$|^[A-Za-z0-9-]{1,63}(\.[A-Za-z0-9-]{1,63})+$")
AWS_REGION = re.compile(r"^[a-z]{2}(-[a-z]+)+-\d$")
KEYFILE_FIELDS = ("client_email", "private_key")
# Reasons are fixed codes: a provider's own text never reaches the account.
HTTP_REASONS = {400: "invalid_credentials", 401: "invalid_credentials", 403: "access_denied"}
AWS_REASONS = {
    "InvalidClientTokenId": "invalid_credentials",
    "SignatureDoesNotMatch": "invalid_credentials",
    "AccessDenied": "access_denied",
    "ExpiredToken": "expired_credentials",
}


def _endpoint() -> str | None:
    """Only the check uses it (LocalStack locally); terraform never sees this variable."""
    return os.getenv("SLD_AWS_CHECK_ENDPOINT_URL") or None


def _aws_keys(secreto: dict, sts) -> dict:
    """The session the job would get: keys, or a SLD-signed token, or the pod role."""
    token = secreto.get("web_identity_token")
    if token:
        found = sts.assume_role_with_web_identity(
            RoleArn=secreto["role_arn"], RoleSessionName="sld-check", WebIdentityToken=token
        )["Credentials"]
        return _temporary(found)
    if secreto.get("access_key_id") and secreto.get("secret_access_key"):
        return {
            "aws_access_key_id": decrypt(secreto["access_key_id"]),
            "aws_secret_access_key": decrypt(secreto["secret_access_key"]),
        }
    if secreto.get("use_irsa"):
        return {}  # the pod role, which the API allowed for this workspace
    raise ValueError("no keys")  # never the worker's ambient identity


def _temporary(found: dict) -> dict:
    return {
        "aws_access_key_id": found["AccessKeyId"],
        "aws_secret_access_key": found["SecretAccessKey"],
        "aws_session_token": found["SessionToken"],
    }


def check_aws(secreto: dict, client: Callable = boto3.client) -> dict:
    region = secreto.get("default_region") or "us-east-1"
    if not AWS_REGION.match(region):
        raise ValueError("region")
    sts = client("sts", region_name=region, endpoint_url=_endpoint())
    keys = _aws_keys(secreto, sts)
    if keys:
        sts = client("sts", region_name=region, endpoint_url=_endpoint(), **keys)
    if secreto.get("role_arn") and not secreto.get("web_identity_token"):
        assumed = sts.assume_role(**assume_role_args(secreto, "sld-check"))
        temporary = _temporary(assumed["Credentials"])
        sts = client("sts", region_name=region, endpoint_url=_endpoint(), **temporary)
    sts.get_caller_identity()
    return {"status": READY, "reason": None}


def _token_verdict(response) -> dict:
    if response.status_code == 200:
        return {"status": READY, "reason": None}
    reason = HTTP_REASONS.get(response.status_code, "provider_unavailable")
    return {"status": NO_ACCESS, "reason": reason}


def _post(post: Callable, url: str, data: dict):
    return post(url, data=data, timeout=TIMEOUT, allow_redirects=False)


def check_azure(secreto: dict, post: Callable = requests.post) -> dict:
    data = {
        "grant_type": "client_credentials",
        "client_id": decrypt(secreto["client_id"]),
        "client_secret": decrypt(secreto["client_secret"]),
        "scope": AZURE_SCOPE,
    }
    tenant = secreto["tenant_id"]
    if not AZURE_TENANT.match(tenant or ""):
        raise ValueError("tenant_id")
    return _token_verdict(_post(post, f"{AZURE_LOGIN}/{tenant}/oauth2/v2.0/token", data))


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _assertion(keyfile: dict) -> str:
    """The service account's signed JWT (RFC 7523), as google-auth builds it."""
    now = int(time.time())
    header = {"alg": "RS256", "typ": "JWT"}
    claims = {
        "iss": keyfile["client_email"],
        "scope": GCP_SCOPE,
        "aud": GCP_TOKEN_URL,
        "iat": now,
        "exp": now + 600,
    }
    signing_input = f"{_b64(json.dumps(header).encode())}.{_b64(json.dumps(claims).encode())}"
    key = serialization.load_pem_private_key(keyfile["private_key"].encode(), password=None)
    signature = key.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{signing_input}.{_b64(signature)}"


def _keyfile(text: str) -> dict:
    """A service-account key: JSON, or the str(dict) shape v1 stores for jobs (read
    as literals only). Either way only its two fields are used; token_uri is not."""
    if len(text) > MAX_KEYFILE:
        raise ValueError("keyfile")
    try:
        found = json.loads(text)
    except json.JSONDecodeError:
        found = ast.literal_eval(text)
    if not isinstance(found, dict) or found.get("type") != "service_account":
        raise ValueError("keyfile")
    if not all(isinstance(found.get(name), str) for name in KEYFILE_FIELDS):
        raise ValueError("keyfile")
    return found


def check_gcp(secreto: dict, post: Callable = requests.post) -> dict:
    keyfile = _keyfile(decrypt(secreto["gcloud_keyfile_json"]))
    data = {
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": _assertion(keyfile),
    }
    return _token_verdict(_post(post, GCP_TOKEN_URL, data))


CHECKS: dict[str, Callable[[dict], dict]] = {
    "aws": check_aws,
    "azure": check_azure,
    "gcp": check_gcp,
    "ssh": check_ssh,
}


def check_account(provider: str, secreto: dict) -> dict:
    """Never raises: any failure is a no_access verdict with a short reason, no secret."""
    check = CHECKS.get(provider)
    if check is None:
        return {"status": NO_ACCESS, "reason": "provider_not_checkable"}
    try:
        return check(secreto or {})
    except ClientError as err:
        code = err.response.get("Error", {}).get("Code")
        return {"status": NO_ACCESS, "reason": AWS_REASONS.get(code, "access_denied")}
    except BotoCoreError, requests.RequestException:
        return {"status": NO_ACCESS, "reason": "provider_unavailable"}
    except InvalidToken:
        return {"status": NO_ACCESS, "reason": "undecryptable"}
    except KeyError, ValueError, SyntaxError, TypeError, MemoryError, RecursionError:
        return {"status": NO_ACCESS, "reason": "invalid_credentials"}
