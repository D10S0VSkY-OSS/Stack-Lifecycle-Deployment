# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SLD_STORAGE_BACKEND: str = os.getenv("SLD_STORAGE_BACKEND", "local")
    SLD_RM_VER: str = os.getenv("SLD_RM_VER", "2.7.0")
    # Display/brand name (override with SLD_BRAND_NAME)
    BRAND_NAME: str = os.getenv("SLD_BRAND_NAME", "Stack Lifecycle Deployment")


settings = Settings()
