# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What differs per cloud: its public settings, its credentials and how they are shown.

A table, as in devportal's providers.py: a new cloud is a new entry, not one more `if`.
Credential names are the v1 column names, so the worker payload keeps its shape.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from src.cloud_accounts.domain.ssh_target import checked_key, checked_target, vcenter_host
from src.clusters.domain.connection import checked_ca, checked_server, checked_token
from src.shared_kernel.domain.errors import ValidationFailedError

AWS, AZURE, GCP, CUSTOM, SSH = "aws", "azure", "gcp", "custom", "ssh"
KUBE = "kubernetes"
VSPHERE = "vsphere"
CREDENTIALS, KEYLESS = "credentials", "keyless"
KEYLESS_AUDIENCE = "sts.amazonaws.com"  # who accepts the run tokens SLD signs
PENDING, READY, NO_ACCESS, UNCHECKED = "pending", "ready", "no_access", "unchecked"

# The table each provider lived in before P5; its id sequence keeps v1 ids going.
LEGACY_TABLES = {
    AWS: "aws_provider",
    AZURE: "azure_provider",
    GCP: "gcloud_provider",
    CUSTOM: "custom_provider",
}
ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")  # fullmatch: no trailing newline


@dataclass(frozen=True)
class ProviderSpec:
    key: str
    settings: tuple[str, ...] = ()  # public, returned as is
    required_settings: tuple[str, ...] = ()
    credentials: tuple[str, ...] = ()  # write-only; () = any variable name (custom)
    # Credentials whose last 4 characters may be shown (ids, never secrets).
    hinted: tuple[str, ...] = ()
    keyless: bool = False
    # A check proves the credentials open the cloud; custom has nothing to call.
    checkable: bool = True
    # (settings, credentials) -> enough to reach the cloud in credentials mode.
    complete: Callable[[dict, dict], bool] = lambda _settings, _credentials: True
    # Credentials as the worker reads them (v1 shape).
    normalize: Callable[[dict], dict] = lambda credentials: credentials
    # Settings checked and normalised beyond their names (SETTINGS_INVALID).
    check_settings: Callable[[dict], dict] = lambda settings: settings
    # Settings that say where the credentials are sent: changing one needs them again.
    destination: tuple[str, ...] = ()


def _has(*names: str) -> Callable[[dict, dict], bool]:
    return lambda _settings, credentials: all(credentials.get(n) for n in names)


def subject_of(workspace_id) -> str:
    """One subject per workspace: a role trusting it serves that workspace only."""
    return f"sld:workspace:{workspace_id}"


def external_id_of(workspace_id) -> str:
    """What SLD sends as sts ExternalId when it assumes a tenant's role_arn: the
    customer requires it in the role's trust policy, so another workspace naming the
    same role_arn is refused by AWS (confused deputy)."""
    return f"sld-{workspace_id}"


def uses_pod_role(provider: str, mode: str, settings: dict | None, credentials: dict) -> bool:
    """An AWS account with no keys of its own and no SLD token runs as whatever the
    worker is: treat it as the pod role whether or not it says use_irsa."""
    if provider != AWS or mode == KEYLESS:
        return False
    has_keys = bool(credentials.get("access_key_id") and credentials.get("secret_access_key"))
    return bool((settings or {}).get("use_irsa")) or not has_keys


def _aws_complete(settings: dict, credentials: dict) -> bool:
    """IRSA accounts carry no key: the worker uses its pod role."""
    return bool(settings.get("use_irsa")) or _has("access_key_id", "secret_access_key")(
        settings, credentials
    )


def _python_keyfile(credentials: dict) -> dict:
    """The keyfile comes as JSON text; the worker reads str(dict) with ast.literal_eval."""
    text = credentials.get("gcloud_keyfile_json")
    if text is None:
        return credentials
    try:
        keyfile = json.loads(text)
    except ValueError as err:
        raise ValidationFailedError("the keyfile is not JSON", "CREDENTIALS_INVALID") from err
    if not isinstance(keyfile, dict):
        raise ValidationFailedError("the keyfile is not a JSON object", "CREDENTIALS_INVALID")
    # Other credential types (external_account...) make Google clients read local files
    # or call arbitrary URLs from our workers.
    google = (
        keyfile.get("token_uri", "https://oauth2.googleapis.com/token")
        == ("https://oauth2.googleapis.com/token")
        and keyfile.get("universe_domain", "googleapis.com") == "googleapis.com"
    )
    if keyfile.get("type") != "service_account" or not google:
        raise ValidationFailedError(
            "the keyfile is not a service account key", "CREDENTIALS_INVALID"
        )
    return credentials | {"gcloud_keyfile_json": str(keyfile)}


PROVIDERS: dict[str, ProviderSpec] = {
    AWS: ProviderSpec(
        AWS,
        settings=("role_arn", "use_irsa"),
        credentials=("access_key_id", "secret_access_key"),
        hinted=("access_key_id",),
        keyless=True,
        complete=_aws_complete,
    ),
    AZURE: ProviderSpec(
        AZURE,
        settings=("subscription_id", "tenant_id"),
        required_settings=("subscription_id", "tenant_id"),
        credentials=("client_id", "client_secret"),
        hinted=("client_id",),
        complete=_has("client_id", "client_secret"),
    ),
    GCP: ProviderSpec(
        GCP,
        credentials=("gcloud_keyfile_json",),
        complete=_has("gcloud_keyfile_json"),
        normalize=_python_keyfile,
    ),
    CUSTOM: ProviderSpec(CUSTOM, checkable=False),
    # A plain server over SSH: the host key is pinned, the private key write-only.
    SSH: ProviderSpec(
        SSH,
        settings=("host", "port", "user", "host_key", "targets"),
        required_settings=("host", "user", "host_key"),
        credentials=("private_key", "passphrase"),
        complete=_has("private_key"),
        normalize=checked_key,
        check_settings=checked_target,
    ),
}


def _cluster_settings(settings: dict) -> dict:
    return {
        "server": checked_server(settings["server"]),
        "ca_cert": checked_ca(settings["ca_cert"]),
    }


def _cluster_token(credentials: dict) -> dict:
    token = credentials.get("token")
    return credentials | ({"token": checked_token(token)} if token else {})


# A cluster for Helm and Kustomize stacks: API server and CA pinned, the token
# write-only; never a kubeconfig (its plugins run commands). The API checks it itself.
PROVIDERS[KUBE] = ProviderSpec(
    KUBE,
    settings=("server", "ca_cert"),
    required_settings=("server", "ca_cert"),
    credentials=("token",),
    destination=("server", "ca_cert"),
    complete=_has("token"),
    normalize=_cluster_token,
    check_settings=_cluster_settings,
)


def _vsphere_settings(settings: dict) -> dict:
    return settings | {
        "vcenter": vcenter_host(settings.get("vcenter")),
        "datacenter": str(settings.get("datacenter") or "").strip()[:80],
        "use_unverified_ssl": bool(settings.get("use_unverified_ssl")),
    }


# VMware vCenter for Terraform and Pulumi's vsphere providers: host, user and a
# write-only password. Changing the vCenter needs the password again.
PROVIDERS[VSPHERE] = ProviderSpec(
    VSPHERE,
    settings=("vcenter", "datacenter", "use_unverified_ssl"),
    required_settings=("vcenter",),
    credentials=("user", "password"),
    hinted=("user",),
    destination=("vcenter", "use_unverified_ssl"),
    checkable=False,
    complete=_has("user", "password"),
    check_settings=_vsphere_settings,
)


def spec_of(provider: str) -> ProviderSpec:
    found = PROVIDERS.get(provider)
    if found is None:
        raise ValidationFailedError(f"no provider {provider!r}", "PROVIDER_NOT_SUPPORTED")
    return found


def checked_settings(spec: ProviderSpec, settings: dict) -> dict:
    unknown = set(settings) - set(spec.settings)
    if unknown:
        raise ValidationFailedError(
            f"unknown settings for {spec.key}: {sorted(unknown)}", "SETTINGS_INVALID"
        )
    missing = [name for name in spec.required_settings if not settings.get(name)]
    if missing:
        raise ValidationFailedError(f"missing settings: {missing}", "SETTINGS_INVALID")
    return spec.check_settings(settings)


def checked_credentials(spec: ProviderSpec, credentials: dict[str, str]) -> dict[str, str]:
    """Known names for a cloud; environment variable names for custom."""
    allowed = set(spec.credentials)

    def valid(name: str) -> bool:
        return name in allowed if allowed else bool(ENV_NAME.fullmatch(name))

    bad = [name for name in credentials if not valid(name)]
    if bad:
        raise ValidationFailedError(f"unknown credentials: {sorted(bad)}", "CREDENTIALS_INVALID")
    return credentials


def checked_variables(variables: dict[str, str]) -> dict[str, str]:
    bad = [k for k in variables if not ENV_NAME.fullmatch(k)]
    if bad:
        raise ValidationFailedError(f"invalid variable names: {sorted(bad)}", "VARIABLES_INVALID")
    return variables


def hints_of(spec: ProviderSpec, credentials: dict[str, str]) -> dict[str, str]:
    """What a response may say about each stored credential: never the value."""
    return {
        name: f"••••{value[-4:]}" if name in spec.hinted and len(value) > 8 else "••••"
        for name, value in credentials.items()
    }
