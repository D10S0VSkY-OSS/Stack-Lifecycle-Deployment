# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from pathlib import Path

import pytest

from src.worker.domain.entities.worker import DeployParams
from src.worker.domain.interfaces.engine import Workspace


@pytest.fixture
def params() -> DeployParams:
    return DeployParams(
        git_repo="https://example.com/repo.git",
        name="vpc",
        stack_name="custom_net",
        environment="dev",
        squad="squad1",
        branch="main",
        iac_type="terraform",
        version="1.9.0",
        variables={"cidr": "10.0.0.0/16"},
        secreto={"custom_provider_keyfile_json": "{}"},
        task_id="t-1",
        workspace_id="ws-a",
    )


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    return Workspace(tmp_path, Path("/bin-cache"), tmp_path / "out" / "o.json")


@pytest.fixture
def no_downloads(monkeypatch):
    """Tool installs resolve to /bin-cache without touching the network."""
    monkeypatch.setattr(
        "src.worker.providers.hashicorp.download.install", lambda tool, version: Path("/bin-cache")
    )


def with_engine(params: DeployParams, iac_type: str, **options) -> DeployParams:
    return params.model_copy(update={"iac_type": iac_type, "engine_options": options})
