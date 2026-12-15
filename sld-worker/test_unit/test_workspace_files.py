# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A repository's symlinks never turn SLD's writes into a write outside the run dir."""

import os
from pathlib import Path

import pytest

from src.worker.application import brownfield
from src.worker.application.saved_plan import SavedPlan
from src.worker.domain.interfaces.engine import Workspace
from src.worker.providers.engines import ENGINES
from src.worker.providers.hashicorp.provider_pins import PINS_FILE
from src.worker.security.workspace_files import UnsafeWorkspaceWrite, write_inside
from test_unit.conftest import with_engine

PIN = {"provider_versions": {"hashicorp/aws": "4.67.0"}}
IMPORT = [{"address": "aws_s3_bucket.b", "id": "b"}]


def _state(params, ws):
    ENGINES["terraform"].write_state_config(params, ws)


def _vars(engine, **options):
    return lambda params, ws: ENGINES[engine].write_variables(
        with_engine(params, engine, **options), ws
    )


def _imports(params, ws):
    brownfield.write_import_blocks(params.model_copy(update={"import_blocks": IMPORT}), ws)


def _saved_plan(name):
    def write(params, ws):
        SavedPlan(b"PK plan", "", "", "lock").write(
            ws.run_root, ws.path / "p.tfplan", ws.path / name
        )

    return write


# (file the repository plants as a symlink, the SLD step that writes it)
WRITERS = [
    ("custom_net-vpc-dev.tf", _state),
    ("vpc.tfvars.json", _vars("terraform")),
    (PINS_FILE, _vars("tofu", **PIN)),
    ("imports.tf", _imports),
    (".sld-cfn-parameters.json", _vars("cloudformation")),
    (".sld-pulumi-config.yaml", _vars("pulumi")),
    ("cdk.json", _vars("cdk")),
    ("p.tfplan", _saved_plan(".terraform.lock.hcl")),
    (".terraform.lock.hcl", _saved_plan(".terraform.lock.hcl")),
]


@pytest.fixture
def checkout(tmp_path):
    """A run dir with the checkout, and a file of the worker's outside it."""
    run_dir, outside = tmp_path / "run", tmp_path / "worker-file"
    (run_dir / "stack").mkdir(parents=True)
    (run_dir / "stack" / "Pulumi.yaml").write_text("name: demo\nruntime: python\n")
    outside.write_text("worker owned")
    return Workspace(run_dir / "stack", root=run_dir), outside


@pytest.mark.parametrize(("planted", "write"), WRITERS)
def test_a_planted_symlink_is_refused_and_its_target_untouched(planted, write, checkout, params):
    workspace, outside = checkout
    (workspace.path / planted).symlink_to(outside)
    with pytest.raises(UnsafeWorkspaceWrite):
        write(params, workspace)
    assert outside.read_text() == "worker owned"


@pytest.mark.parametrize(("planted", "write"), WRITERS)
def test_without_a_symlink_each_writer_still_writes(planted, write, checkout, params):
    workspace, _ = checkout
    write(params, workspace)
    assert (workspace.path / planted).is_file()


def test_a_symlinked_parent_directory_is_refused(tmp_path, params):
    run_dir, elsewhere = tmp_path / "run", tmp_path / "elsewhere"
    run_dir.mkdir()
    elsewhere.mkdir()
    (run_dir / "stack").symlink_to(elsewhere, target_is_directory=True)  # project_path
    workspace = Workspace(run_dir / "stack", root=run_dir)
    with pytest.raises(UnsafeWorkspaceWrite, match="outside the run dir"):
        _vars("terraform")(params, workspace)
    assert list(elsewhere.iterdir()) == []


def test_a_fifo_or_directory_is_refused_and_a_new_file_is_private(tmp_path):
    os.mkfifo(tmp_path / "fifo")
    (tmp_path / "dir").mkdir()
    for name in ("fifo", "dir"):
        with pytest.raises(UnsafeWorkspaceWrite):
            write_inside(tmp_path, tmp_path / name, "x")
    write_inside(tmp_path, tmp_path / "new.tf", "x")
    assert (tmp_path / "new.tf").stat().st_mode & 0o777 == 0o600


def test_an_existing_regular_file_is_replaced(tmp_path):
    target = Path(tmp_path / "cdk.context.json")
    target.write_text("old content that is longer")
    write_inside(tmp_path, target, b"new")
    assert target.read_bytes() == b"new"
