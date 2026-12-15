# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

# https://docs.microsoft.com/en-us/azure/storage/blobs/storage-quickstart-blobs-python?tabs=environment-variable-linux

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    CONTAINER: str = os.getenv("SLD_CONTAINER", "sld-remote-state")
    # Optional: unset means use the default Azure credential chain (managed identity).
    # Typing it as plain `str` would reject None and crash this backend at import.
    AZURE_STORAGE_CONNECTION_STRING: str | None = os.getenv("AZURE_STORAGE_CONNECTION_STRING")


settings = Settings()
