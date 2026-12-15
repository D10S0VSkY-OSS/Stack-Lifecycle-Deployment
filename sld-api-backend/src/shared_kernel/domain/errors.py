# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Domain errors. The HTTP layer maps each one to a status code in one table."""


class DomainError(Exception):
    """Base class for every expected business failure."""

    code = "DOMAIN_ERROR"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.code


class NotFoundError(DomainError):
    """Missing, or owned by another tenant: both look the same to the caller."""

    code = "NOT_FOUND"


class UnauthenticatedError(DomainError):
    code = "UNAUTHENTICATED"


class ForbiddenError(DomainError):
    """Visible to the caller, but the action is not allowed."""

    code = "FORBIDDEN"


class ConflictError(DomainError):
    code = "CONFLICT"


class ValidationFailedError(DomainError):
    code = "VALIDATION_FAILED"


class UnavailableError(DomainError):
    """A dependency needed to answer is down (database, worker); fail closed."""

    code = "UNAVAILABLE"
