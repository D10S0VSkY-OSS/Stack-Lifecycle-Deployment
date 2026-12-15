# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Use cases of /workspaces/{ws}/integrations (v2).

Integrations hold workspace credentials (git tokens, trackers), so reading and changing
them needs integrations:read / :write across the workspace, as v1's admin gate did.
`projects` narrows which projects' deployments may use one (v1 squad names).
"""

from collections.abc import Callable

from src.integrations.application.dto import IntegrationCreate, IntegrationOut, IntegrationUpdate
from src.shared_kernel.application.pagination import PageOut
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.domain.errors import ConflictError, ValidationFailedError
from src.shared_kernel.domain.pagination import Page, PageRequest
from src.tenancy.application.guards import found

SquadOf = Callable[[str], str]  # project ref -> its v1 squad
Seal = Callable[[str], str]


def _squads(squad_of: SquadOf, refs: list[str] | None) -> list[str]:
    return [squad_of(ref) for ref in refs] if refs else ["*"]


def list_integrations(repo, request: PageRequest) -> PageOut[IntegrationOut]:
    page = Page.of(repo.newest_first(request.cursor, request.limit), request, lambda r: str(r.id))
    return PageOut[IntegrationOut](
        items=[IntegrationOut.of(r) for r in page.items], next_cursor=page.next_cursor
    )


def _unique(repo, name: str, row_id=None) -> None:
    other = repo.named(name)
    if other is not None and other.id != row_id:
        raise ConflictError("an integration with that name exists", "INTEGRATION_NAME_TAKEN")


def create_integration(repo, squad_of: SquadOf, seal: Seal, data: IntegrationCreate):
    _unique(repo, data.name)
    row = repo.create(
        name=data.name,
        provider=data.provider,
        base_url=data.base_url,
        username=data.username,
        token=seal(data.token),
        squad=_squads(squad_of, data.projects),
        extra={key: seal(value) for key, value in data.extra.items()},
        created_at=utc_now(),
    )
    return IntegrationOut.of(row)


def check_rebinding(row, changes: dict) -> None:
    """A token goes only where it was meant for: a new endpoint needs a new token."""
    moved = any(f in changes and changes[f] != getattr(row, f) for f in ("base_url", "provider"))
    if moved and not changes.get("token"):
        raise ValidationFailedError(
            "a new base URL or provider needs its token in the same request", "TOKEN_REQUIRED"
        )


def update_integration(repo, squad_of: SquadOf, seal: Seal, row_id: str, data: IntegrationUpdate):
    row = found(repo, row_id, "integration")
    changes = data.model_dump(exclude_unset=True)
    check_rebinding(row, changes)
    if changes.get("name"):
        _unique(repo, changes["name"], row.id)
    for field in ("name", "base_url", "username"):
        if field in changes:
            setattr(row, field, changes[field])
    if changes.get("token"):
        row.token = seal(changes["token"])
    if "projects" in changes:
        row.squad = _squads(squad_of, changes["projects"])
    if changes.get("extra") is not None:
        sealed = {key: seal(value) for key, value in changes["extra"].items()}
        row.extra = dict(row.extra or {}) | sealed
    row.updated_at = utc_now()
    repo.save()
    return IntegrationOut.of(row)
