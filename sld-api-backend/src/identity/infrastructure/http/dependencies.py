# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The caller as a route dependency; the guard already resolved and checked it."""

from typing import Annotated

from fastapi import Depends, Request

from src.identity.domain.principal import Principal
from src.shared_kernel.domain.errors import UnauthenticatedError


def current_principal(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if principal is None:
        raise UnauthenticatedError("authentication required")
    return principal


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
