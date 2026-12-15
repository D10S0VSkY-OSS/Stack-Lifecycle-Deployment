# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.storage.blob import BlobServiceClient

from configs.azure_blob_storage import settings
from storage.objects import StateStorage


class BlobStore:
    def __init__(self, container) -> None:
        self._container = container

    def read(self, name: str) -> bytes | None:
        try:
            return self._container.download_blob(name).readall()
        except ResourceNotFoundError:
            return None

    def write(self, name: str, data: bytes) -> None:
        self._container.upload_blob(name, data, overwrite=True)

    def create(self, name: str, data: bytes) -> bool:
        try:
            self._container.upload_blob(name, data, overwrite=False)
        except ResourceExistsError:
            return False
        return True

    def delete(self, name: str) -> bool:
        try:
            self._container.delete_blob(name)
        except ResourceNotFoundError:
            return False
        return True


def build() -> StateStorage:
    service = BlobServiceClient.from_connection_string(settings.AZURE_STORAGE_CONNECTION_STRING)
    return StateStorage(BlobStore(service.get_container_client(settings.CONTAINER)))
