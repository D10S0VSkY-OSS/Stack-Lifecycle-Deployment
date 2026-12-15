# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""An account as the worker receives it: secrets sealed, names as the worker reads them."""

import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, constr


class AwsWorkerAccount(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    squad: str
    environment: str
    default_region: str | None
    role_arn: str | None
    use_irsa: bool = False
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    extra_variables: dict[str, Any] | None = None


class AzureWorkerAccount(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | None = None
    squad: constr(strip_whitespace=True)
    environment: constr(strip_whitespace=True)
    subscription_id: constr(strip_whitespace=True)
    tenant_id: constr(strip_whitespace=True)
    created_at: datetime.datetime | None = None
    updated_at: datetime.datetime | None = None
    client_id: str
    client_secret: str
    extra_variables: dict[str, Any] | None = None


class GcpWorkerAccount(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    squad: str
    environment: str
    gcloud_keyfile_json: str
    extra_variables: dict[str, Any] | None = None
