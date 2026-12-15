# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

# https://cloud.google.com/storage/docs/reference/libraries#create-service-account-console

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    BUCKET: str = os.getenv("SLD_BUCKET", "sld-remote-state")
    # Optional: unset means use Application Default Credentials (workload identity).
    # Typing it as plain `str` would reject None and crash this backend at import.
    GOOGLE_APPLICATION_CREDENTIALS: str | None = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")


settings = Settings()
