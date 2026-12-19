# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Request and response models of /cloud-accounts. Credentials are write-only: a
response says which ones are stored (masked hints, has_secret), never their values."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from src.shared_kernel.domain.clock import utc_iso

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
Provider = Literal["aws", "azure", "gcp", "custom", "ssh", "kubernetes", "vsphere"]
Mode = Literal["credentials", "keyless"]
Secrets = dict[str, str]
# Names the worker's own clients read (where AWS, git and HTTP go, whom they trust),
# plus SLD's own. The worker drops them too (providers_credentials.RESERVED_PREFIXES).
RESERVED_VARIABLES = (
    "SLD_SSH_", "SLD_SHIM_", "GIT_", "SSH_", "TF_VAR_SLD_SSH_", "ANSIBLE_", "KUBE", "HELM_",
    "BOTO_",
    "AWS_ENDPOINT_URL", "AWS_ROLE_", "AWS_WEB_IDENTITY", "AWS_CONFIG_FILE", "AWS_CA_BUNDLE",
    "AWS_SHARED_CREDENTIALS_FILE", "AWS_IGNORE_CONFIGURED", "HTTP_PROXY", "HTTPS_PROXY",
    "ALL_PROXY", "NO_PROXY", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "SSL_CERT_", "PYTHON", "LD_",
)  # fmt: skip


def _no_reserved(variables: dict[str, str] | None) -> dict[str, str] | None:
    taken = sorted(k for k in variables or {} if k.upper().startswith(RESERVED_VARIABLES))
    if taken:
        raise ValueError(f"reserved variable names: {', '.join(taken[:10])}")
    return variables


Variables = Annotated[Secrets, AfterValidator(_no_reserved)]


class BindingIn(BaseModel):
    """A project, or every project by explicit opt-in; never both, never neither."""

    model_config = _STRICT
    project: str | None = Field(default=None, max_length=64, description="id or slug")
    all_projects: bool = Field(default=False, description="serve every project of the workspace")
    environment: str | None = Field(default=None, max_length=64, description="id; null = any")

    @model_validator(mode="after")
    def _one_project_scope(self) -> BindingIn:
        if bool(self.project) == self.all_projects:
            raise ValueError("name a project or set all_projects, not both")
        return self


class AccountCreate(BaseModel):
    model_config = _STRICT
    provider: Provider
    name: str = Field(min_length=1, max_length=120)
    mode: Mode = "credentials"
    region: str | None = Field(default=None, max_length=64)
    settings: dict[str, str | bool] = Field(default_factory=dict, description="public references")
    credentials: Secrets = Field(default_factory=dict, description="write-only")
    variables: Variables = Field(default_factory=dict, description="write-only environment")
    bindings: list[BindingIn] = Field(default_factory=list, max_length=100)


class AccountUpdate(BaseModel):
    """Omitted fields keep their value; credentials sent replace only those named."""

    model_config = _STRICT
    name: str | None = Field(default=None, min_length=1, max_length=120)
    region: str | None = Field(default=None, max_length=64)
    settings: dict[str, str | bool] | None = None
    credentials: Secrets | None = None
    variables: Variables | None = Field(default=None, description="replaces every variable")


class BindingsPut(BaseModel):
    model_config = _STRICT
    bindings: list[BindingIn] = Field(max_length=100)


class BindingOut(BaseModel):
    project_id: str | None = Field(description='null with all_projects false: v1 squad "*"')
    all_projects: bool
    environment_id: str | None
    legacy_id: int = Field(description="the v1 account id (scans and v1 routes use it)")


class AccountOut(BaseModel):
    id: str
    provider: Provider
    name: str
    mode: Mode
    region: str | None
    settings: dict[str, str | bool]
    credential_hints: dict[str, str] = Field(description="masked; never the value")
    variable_names: list[str]
    has_secret: bool
    status: str = Field(description="pending, ready, no_access or unchecked")
    reason: str | None
    checked_at: str | None
    bindings: list[BindingOut]
    created_at: str


class CheckOut(BaseModel):
    account_id: str
    status: str


class KeylessSetup(BaseModel):
    issuer: str
    audience: str
    subject: str


class ProviderOut(BaseModel):
    key: Provider
    modes: list[Mode]
    settings: list[str]
    credentials: list[str] = Field(description="empty: any environment variable name")
    keyless: KeylessSetup | None = Field(description="null: federation is not configured")
    external_id: str | None = Field(
        default=None, description="AWS: the sts:ExternalId the role's trust policy must require"
    )
    checkable: bool = Field(default=True, description="false: there is nothing to check")


def iso_or_none(moment) -> str | None:
    return utc_iso(moment) if moment else None
