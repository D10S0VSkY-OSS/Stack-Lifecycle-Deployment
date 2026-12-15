# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The icons a stack may show: a key the web draws, never a path or a URL.

Anything else is a 422 on input. The web mirrors this list (features/stacks/lib/icons.ts);
none means the web draws the engine's logo.
"""

from typing import Annotated, Literal, get_args

from pydantic import StringConstraints

StackIcon = Literal[
    # clouds and platforms
    "aws",
    "azure",
    "gcp",
    "kubernetes",
    "cloudflare",
    "digitalocean",
    "docker",
    "helm",
    "hetzner",
    "openstack",
    # generic
    "network",
    "database",
    "storage",
    "compute",
    "queue",
    "security",
    "monitoring",
    "serverless",
    "container",
    "globe",
    "box",
]
STACK_ICONS: tuple[str, ...] = get_args(StackIcon)

# An image of the original SLD gallery (web/public/static/assets/img/gallery), in the
# form the v1 dashboard stored it; never a URL or a path out of the gallery. "" = none.
GALLERY_PATH = (
    r"(?:/static/assets/img/gallery/(?:[A-Za-z0-9 _+&(),-][A-Za-z0-9 ._+&(),-]*/){1,2}"
    r"[A-Za-z0-9 _+&(),-][A-Za-z0-9 ._+&(),-]*\.svg)?"
)
GalleryPath = Annotated[str, StringConstraints(max_length=255, pattern=f"^{GALLERY_PATH}$")]
