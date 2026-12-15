# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    BUCKET: str = os.getenv("SLD_BUCKET", "sld-remote-state")
    REGION: str = os.getenv("AWS_DEFAULT_REGION", "eu-west-1")
    # Optional on purpose: under IRSA there are NO static keys, so these are None
    # and boto3 falls back to the pod's web-identity role. Typing them as a plain
    # `str` made pydantic reject None and crash the S3 backend at import time.
    AWS_ACCESS_KEY: str | None = os.getenv("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY: str | None = os.getenv("AWS_SECRET_ACCESS_KEY")


settings = Settings()
