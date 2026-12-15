# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Workspace branding use cases: every member reads it, branding:write changes it."""

import hashlib
from collections.abc import Callable
from typing import Protocol

from src.branding.application.dto import BrandingIn, BrandingOut
from src.branding.domain.logo import LogoImage, sniff
from src.branding.domain.look import Look, ensure_readable
from src.shared_kernel.domain.errors import NotFoundError
from src.tenancy.domain.workspace import WorkspaceContext

EDIT = "branding:write"
# sha (8 hex) -> the logo's URL, relative to the API root
LogoUrl = Callable[[str], str]
# (bytes, mime) -> the same picture redrawn from its pixels
Redraw = Callable[[bytes, str], bytes]


class BrandingStore(Protocol):
    """One workspace's branding; a save is committed, or a 409 when two first ones meet."""

    def find(self): ...

    def logo(self) -> LogoImage | None: ...

    def save_look(self, look: Look, user_id: int): ...

    def save_logo(self, image: LogoImage | None, user_id: int): ...


def _out(repo: BrandingStore, context: WorkspaceContext, logo_url: LogoUrl) -> BrandingOut:
    row = repo.find()
    url = logo_url(row.logo_sha) if row is not None and row.logo_sha else None
    return BrandingOut.of(row, url, context.allows(EDIT))


def get_branding(repo: BrandingStore, context: WorkspaceContext, logo_url: LogoUrl) -> BrandingOut:
    return _out(repo, context, logo_url)


def update_branding(
    repo: BrandingStore, context: WorkspaceContext, data: BrandingIn, logo_url: LogoUrl
) -> BrandingOut:
    repo.save_look(ensure_readable(data.look()), context.principal.user_id)
    return _out(repo, context, logo_url)


def upload_logo(
    repo: BrandingStore,
    context: WorkspaceContext,
    redraw: Redraw,
    data: bytes,
    logo_url: LogoUrl,
) -> BrandingOut:
    """Typed by its bytes, then redrawn from its pixels; the stored file is ours, not theirs."""
    mime = sniff(data)
    clean = redraw(data, mime)
    sha = hashlib.sha256(clean).hexdigest()[:8]
    repo.save_logo(LogoImage(clean, mime, sha), context.principal.user_id)
    return _out(repo, context, logo_url)


def delete_logo(repo: BrandingStore, context: WorkspaceContext, logo_url: LogoUrl) -> BrandingOut:
    repo.save_logo(None, context.principal.user_id)
    return _out(repo, context, logo_url)


def logo_image(repo: BrandingStore) -> LogoImage:
    image = repo.logo()
    if image is None:
        raise NotFoundError("this workspace has no logo")
    return image
