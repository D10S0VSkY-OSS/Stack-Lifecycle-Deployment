# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel, Field


class SsoProviderOut(BaseModel):
    name: str
    label: str


class SsoStartIn(BaseModel):
    return_to: str = Field("/", max_length=500)


class SsoStartOut(BaseModel):
    authorize_url: str
    pending: str = Field(description="Sealed by the API; the BFF keeps it in an HttpOnly cookie")


class SsoCallbackIn(BaseModel):
    code: str = Field(min_length=1, max_length=4096)
    state: str = Field(min_length=1, max_length=200)
    pending: str = Field(min_length=1, max_length=4096)


class SsoSessionOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    return_to: str


class LinkedIdentityOut(BaseModel):
    id: int
    provider: str
    email: str = Field(description="The address the provider showed when it was linked")
