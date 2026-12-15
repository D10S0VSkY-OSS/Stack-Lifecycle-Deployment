# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A stack pins an unpinned repository's providers through `provider_versions`."""

import hcl2
import pytest

from src.worker.domain.interfaces.engine import EngineOptionsError
from src.worker.providers.engines import ENGINES
from src.worker.providers.hashicorp.provider_pins import PINS_FILE
from test_unit.conftest import with_engine

PIN = {"provider_versions": {"hashicorp/aws": "4.67.0", "registry.opentofu.org/a/b": "1.0.0"}}


@pytest.mark.parametrize("engine", ["terraform", "tofu"])
def test_a_pin_is_written_as_an_override_terraform_and_tofu_read(engine, params, workspace):
    ENGINES[engine].validate_options(PIN)
    ENGINES[engine].write_variables(with_engine(params, engine, **PIN), workspace)
    tree = hcl2.loads((workspace.path / PINS_FILE).read_text())
    [required] = tree["terraform"][0]["required_providers"]
    assert required == {
        "aws": {"source": "hashicorp/aws", "version": "4.67.0"},
        "b": {"source": "registry.opentofu.org/a/b", "version": "1.0.0"},
    }
    assert (workspace.path / f"{params.name}.tfvars.json").exists()


def test_without_a_pin_no_override_is_written(params, workspace):
    ENGINES["terraform"].write_variables(params, workspace)
    assert not (workspace.path / PINS_FILE).exists()


@pytest.mark.parametrize(
    "options",
    [
        {"flags": {}},
        {"provider_versions": {"hashicorp/aws": "~> 6.0"}},  # a range floats again
        {"provider_versions": {"hashicorp/aws": ">= 4"}},
        {"provider_versions": {"hashicorp/aws": '4.67.0" }\nprovider "x'}},
        {"provider_versions": {'hashicorp/aws" }': "4.67.0"}},
        {"provider_versions": {"aws": "4.67.0"}},  # namespace/type required
        {"provider_versions": {"hashicorp/aws": "4.67.0", "evil/aws": "1.0.0"}},
        {"provider_versions": {f"n/t{i}": "1.0.0" for i in range(33)}},
    ],
)
def test_anything_else_is_refused_before_it_reaches_hcl(options, params, workspace):
    with pytest.raises(EngineOptionsError):
        ENGINES["terraform"].validate_options(options)
    with pytest.raises(EngineOptionsError):
        ENGINES["tofu"].write_variables(with_engine(params, "tofu", **options), workspace)
    assert not (workspace.path / PINS_FILE).exists()
