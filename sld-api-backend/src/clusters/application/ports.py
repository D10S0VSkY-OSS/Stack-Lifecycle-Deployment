# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What browsing and operating a cluster needs from its API server."""

from typing import Protocol

# How a patch body is read: merged into the object, or applied with field ownership.
MERGE = "application/merge-patch+json"
APPLY = "application/apply-patch+yaml"


class ClusterApi(Protocol):
    """Domain errors only: NotFoundError for what the cluster does not serve."""

    def get(self, path: str, params: dict | None = None) -> dict: ...

    def text(self, path: str, params: dict | None = None) -> str: ...

    def patch(
        self, path: str, body: str | dict, content_type: str, params: dict | None = None
    ) -> dict: ...

    def delete(self, path: str) -> dict: ...
