# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pydantic import BaseModel, ConfigDict, Field


class McpTokenCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)


class McpTokenOut(BaseModel):
    id: str
    name: str
    created_at: str
    expires_at: str
    last_used_at: str | None


class McpTokenCreated(McpTokenOut):
    token: str  # shown once: only its sha256 is kept


class McpDelegationOut(BaseModel):
    workspace_id: str
    delegation: str
