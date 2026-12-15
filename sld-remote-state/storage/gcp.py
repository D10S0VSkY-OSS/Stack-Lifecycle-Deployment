# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import storage

from configs.gcp_cloud_storage import settings
from storage.objects import StateStorage


class GcsStore:
    def __init__(self, bucket) -> None:
        self._bucket = bucket

    def read(self, name: str) -> bytes | None:
        try:
            return self._bucket.blob(name).download_as_bytes()
        except NotFound:
            return None

    def write(self, name: str, data: bytes) -> None:
        self._bucket.blob(name).upload_from_string(data)

    def create(self, name: str, data: bytes) -> bool:
        try:
            self._bucket.blob(name).upload_from_string(data, if_generation_match=0)
        except PreconditionFailed:
            return False
        return True

    def delete(self, name: str) -> bool:
        try:
            self._bucket.blob(name).delete()
        except NotFound:
            return False
        return True


def build() -> StateStorage:
    return StateStorage(GcsStore(storage.Client().bucket(settings.BUCKET)))
