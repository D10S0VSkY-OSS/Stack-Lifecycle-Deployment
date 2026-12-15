# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Account checks with every cloud call stubbed: nothing here reaches a real cloud."""

import json
from types import SimpleNamespace

from botocore.exceptions import ClientError
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from config.api import settings
from src.worker.application import account_check


def _enc(value: str) -> str:
    return Fernet(settings.SECRET_VAULT).encrypt(value.encode()).decode()


class FakeSts:
    def __init__(self, calls, deny=False):
        self.calls, self.deny = calls, deny

    def get_caller_identity(self):
        if self.deny:
            raise ClientError({"Error": {"Code": "InvalidClientTokenId"}}, "GetCallerIdentity")
        self.calls.append("identity")
        return {"Arn": "arn:aws:iam::000000000000:user/test"}

    def assume_role(self, **kwargs):
        self.calls.append(("assume", kwargs["RoleArn"], kwargs.get("ExternalId")))
        return {"Credentials": {"AccessKeyId": "A", "SecretAccessKey": "S", "SessionToken": "T"}}


def _client(calls, deny=False):
    def make(service, **kwargs):
        calls.append(("client", kwargs.get("aws_access_key_id"), kwargs.get("endpoint_url")))
        return FakeSts(calls, deny)

    return make


def test_aws_keys_reach_sts_through_the_check_endpoint(monkeypatch):
    monkeypatch.setenv("SLD_AWS_CHECK_ENDPOINT_URL", "http://localhost:4566")
    calls = []
    secreto = {"access_key_id": _enc("test"), "secret_access_key": _enc("test")}
    assert account_check.check_aws(secreto, client=_client(calls)) == {
        "status": "ready",
        "reason": None,
    }
    assert ("client", "test", "http://localhost:4566") in calls and "identity" in calls


def test_aws_role_is_assumed_and_a_denial_is_no_access(monkeypatch):
    calls = []
    secreto = {
        "access_key_id": _enc("k"),
        "secret_access_key": _enc("s"),
        "role_arn": "arn:aws:iam::1:role/r",
        "external_id": "sld-ws",
    }
    account_check.check_aws(secreto, client=_client(calls))
    assert ("assume", "arn:aws:iam::1:role/r", "sld-ws") in calls
    monkeypatch.setitem(
        account_check.CHECKS, "aws", lambda s: account_check.check_aws(s, _client([], deny=True))
    )
    verdict = account_check.check_account("aws", secreto)
    assert verdict == {"status": "no_access", "reason": "invalid_credentials"}


def _response(status, body):
    return SimpleNamespace(status_code=status, json=lambda: body, content=b"x")


def test_azure_token_fetch(monkeypatch):
    sent = {}

    def post(url, data, timeout, allow_redirects):
        sent.update(url=url, data=data)
        return _response(200, {"access_token": "t"})

    secreto = {
        "client_id": _enc("cid"),
        "client_secret": _enc("cs"),
        "tenant_id": "ten.onmicrosoft.com",
    }
    assert account_check.check_azure(secreto, post=post)["status"] == "ready"
    assert (
        sent["url"] == "https://login.microsoftonline.com/ten.onmicrosoft.com/oauth2/v2.0/token"
        and sent["data"]["client_secret"] == "cs"
    )
    denied = account_check.check_azure(
        secreto, post=lambda *a, **k: _response(401, {"error": "<script>leak</script>"})
    )
    assert denied == {"status": "no_access", "reason": "invalid_credentials"}
    evil = secreto | {"tenant_id": "evil.example/../x?"}
    assert account_check.check_account("azure", evil)["reason"] == "invalid_credentials"


def test_gcp_ignores_the_keyfile_token_uri():
    key = rsa.generate_private_key(65537, 2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    keyfile = {
        "type": "service_account",
        "client_email": "a@p.iam.gserviceaccount.com",
        "token_uri": "http://169.254.169.254/latest/meta-data/",
        "private_key": pem,
    }
    sent = {}

    def post(url, data, timeout, allow_redirects):
        sent.update(url=url, data=data, redirects=allow_redirects)
        return _response(200, {"access_token": "t"})

    assert (
        account_check.check_gcp({"gcloud_keyfile_json": _enc(str(keyfile))}, post=post)["status"]
        == "ready"
    )
    assert sent == {
        "url": "https://oauth2.googleapis.com/token",
        "data": sent["data"],
        "redirects": False,
    }
    assert sent["data"]["assertion"].count(".") == 2
    as_json = {"gcloud_keyfile_json": _enc(json.dumps(keyfile))}
    assert account_check.check_gcp(as_json, post=post)["status"] == "ready"
    for bad in ("[1, 2]", "{'type': 'user'}", "__import__('os')", "x" * 70000):
        verdict = account_check.check_account("gcp", {"gcloud_keyfile_json": _enc(bad)})
        assert verdict == {"status": "no_access", "reason": "invalid_credentials"}


def test_bad_payloads_are_no_access_never_an_exception():
    assert account_check.check_account("custom", {})["reason"] == "provider_not_checkable"
    assert account_check.check_account("azure", {})["status"] == "no_access"
    garbled = {"access_key_id": "not-a-token", "secret_access_key": "x"}
    assert account_check.check_account("aws", garbled)["reason"] == "undecryptable"


def test_a_keyless_job_gets_temporary_keys_from_its_token(monkeypatch):
    from src.worker.security import providers_credentials as creds

    seen = {}

    class Sts:
        def assume_role_with_web_identity(self, **kwargs):
            seen.update(kwargs)
            return {
                "Credentials": {"AccessKeyId": "A", "SecretAccessKey": "S", "SessionToken": "T"}
            }

    monkeypatch.setattr(creds.boto3, "client", lambda *a, **k: Sts())
    for name in creds.CLOUD_CRED_ENV:
        monkeypatch.delenv(name, raising=False)
    secreto = {
        "role_arn": "arn:aws:iam::1:role/r",
        "web_identity_token": "jwt",
        "default_region": "eu-west-1",
    }
    creds.aws_credentials_context(secreto, "squad-dev-x")
    assert (seen["RoleArn"], seen["WebIdentityToken"]) == ("arn:aws:iam::1:role/r", "jwt")
    import os

    assert (os.environ["AWS_SESSION_TOKEN"], os.environ["AWS_DEFAULT_REGION"]) == ("T", "eu-west-1")
    creds.scrub_cloud_creds()


def test_a_job_assumes_the_tenant_role_with_its_external_id(monkeypatch):
    from src.worker.security import providers_credentials as creds

    seen = {}

    class Sts:
        def assume_role(self, **kwargs):
            seen.update(kwargs)
            return {
                "Credentials": {"AccessKeyId": "A", "SecretAccessKey": "S", "SessionToken": "T"}
            }

    monkeypatch.setattr(creds.boto3, "client", lambda *a, **k: Sts())
    for name in creds.CLOUD_CRED_ENV:
        monkeypatch.delenv(name, raising=False)
    secreto = {
        "access_key_id": _enc("k"),
        "secret_access_key": _enc("s"),
        "default_region": "eu-west-1",
        "role_arn": "arn:aws:iam::1:role/r",
        "external_id": "sld-ws",
    }
    creds.aws_credentials_context(secreto, "squad-dev-x")
    assert (seen["RoleArn"], seen["ExternalId"]) == ("arn:aws:iam::1:role/r", "sld-ws")
    creds.scrub_cloud_creds()


def test_a_tenant_region_never_picks_the_sts_host():
    secreto = {"access_key_id": _enc("k"), "secret_access_key": _enc("s")}
    evil = secreto | {"default_region": "evil.example.com#"}
    assert account_check.check_account("aws", evil)["reason"] == "invalid_credentials"


def test_aws_without_keys_is_refused_unless_irsa():
    assert account_check.check_account("aws", {"default_region": "eu-west-1"}) == {
        "status": "no_access",
        "reason": "invalid_credentials",
    }
    calls = []
    irsa = {"use_irsa": True, "role_arn": "arn:aws:iam::1:role/r", "external_id": "sld-ws"}
    assert account_check.check_aws(irsa, client=_client(calls))["status"] == "ready"
    assert ("assume", "arn:aws:iam::1:role/r", "sld-ws") in calls
