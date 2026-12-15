# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The steps a pipeline task runs, each delegating to the stack's engine.

Every step raises Exception(<result dict>) on failure: the API parses it back.
"""

import base64
import json
import logging
from pathlib import Path

import redis

from config.api import settings
from src.worker.application import brownfield, trusted_show
from src.worker.application.policy_gate import Gate, PolicyRefused, opa_gate, plan_input
from src.worker.application.run_action import run_action
from src.worker.application.saved_plan import LOCK_FILE, SavedPlan
from src.worker.domain.entities.worker import DeployParams, RepoParams
from src.worker.domain.interfaces.engine import IacEngine, Workspace
from src.worker.providers.engines import engine_for
from src.worker.providers.hashicorp.artifact import clone
from src.worker.tasks.helpers.run_dir import base_dir

r = redis.Redis(host=settings.CACHE_SERVER, port=6379, db=2, decode_responses=True)


def _checked(result: dict, ok_codes: tuple[int, ...] = (0,)) -> dict:
    if result["rc"] not in ok_codes:
        raise Exception(result)
    return result


def _step(name: str, action, *args) -> dict:
    """Run a setup step; turn any error into the {"command","rc","stdout"} shape."""
    try:
        detail = action(*args)
    except Exception as err:
        raise Exception({"command": name, "rc": 1, "stdout": str(err)}) from err
    return {"command": name, "rc": 0, "stdout": detail or ""}


class Pipeline:
    def __init__(
        self,
        params: DeployParams | RepoParams,
        engine: IacEngine | None = None,
        gate: Gate = opa_gate,
        saved_plan: SavedPlan | None = None,
    ):
        self.params = params
        self.engine = engine or engine_for(params.iac_type)
        self.binaries = Path()
        self.gate = gate
        self.saved_plan = saved_plan  # the apply step of a gated container deploy

    def workspace(self) -> Workspace:
        p = self.params
        path = base_dir(p.run_identity, p.project_path or "")
        return Workspace(Path(path), self.binaries, root=Path(base_dir(p.run_identity)))

    def locked_task(self):
        logging.info("Locking task %s", self.params.lock_key)
        r.set(self.params.lock_key, "Locked")
        r.expire(self.params.lock_key, settings.TASK_LOCKED_EXPIRED)

    def unlock_task(self):
        r.delete(self.params.lock_key)

    def download_git_repo(self) -> dict:
        return _checked(clone(self.params))

    def download_binary(self) -> dict:
        def install():
            self.binaries = self.engine.install(self.params)
            return f"{self.engine.name} ready in {self.binaries}"

        return _step("binaryDownload", install)

    def set_remote_state(self) -> dict:
        return _step("tfserver", self.engine.write_state_config, self.params, self.workspace())

    def set_tfvars(self) -> dict:
        return _step("tfvars", self.engine.write_variables, self.params, self.workspace())

    def get_variables(self) -> dict:
        def discover():
            self.engine.validate_options(self.params.engine_options)
            return json.dumps(self.engine.discover_variables(self.params, self.workspace()))

        return _step("get_vars_json", discover)

    def set_import_blocks_unless_managed(self) -> dict:
        """Gated apply of an Import deployment: re-inject its import {} blocks only
        while the state manages nothing yet (else terraform says "already managed")."""
        if not self.params.import_blocks:
            return {"command": "import_blocks", "rc": 0, "stdout": "no import blocks"}
        if brownfield.state_has_resources(self.params):
            skipped = "state already manages resources; import blocks skipped"
            return {"command": "import_blocks", "rc": 0, "stdout": skipped}
        return self.set_import_blocks()

    def set_import_blocks(self) -> dict:
        return _step("import_blocks", brownfield.write_import_blocks, self.params, self.workspace())

    def _execute(self, action: str, ok_codes: tuple[int, ...] = (0,)) -> dict:
        return _checked(run_action(self.engine, self.params, action, self.binaries), ok_codes)

    def execute_import(self) -> dict:
        """Read-only adoption: generates config + plan, NO apply."""
        result = run_action(self.engine, self.params, "import", self.binaries)
        generated = brownfield.generated_config(self.workspace())
        if generated is not None:  # captured before the task wipes the run dir
            result["generated_config"] = generated
        return _checked(result)

    def execute_plan(self) -> dict:
        return self._execute("plan")

    def check_policies(self) -> None:
        """The plan gate (policy_gate.py); nothing to do when the API set none."""
        if not getattr(self.params, "policy_gate", ""):
            return
        show = getattr(self.engine, "plan_json", None)  # terraform family only
        plan = show(self.params, self.workspace()) if show else None
        self.gate(plan_input(self.params, plan))

    def execute_apply(self) -> dict:
        return self._execute("apply")

    def _plan_path(self) -> Path:
        return self.workspace().path / f"{self.params.name}.tfplan"

    def export_plan(self) -> dict:
        """The plan step's result: the plan file and its provider locks."""
        lock = self.workspace().path / LOCK_FILE
        return {
            "plan_file": base64.b64encode(self._plan_path().read_bytes()).decode(),
            "lock_file": lock.read_text() if lock.is_file() else "",
        }

    def _restore(self) -> SavedPlan:
        if self.saved_plan is None:
            raise PolicyRefused("POLICY_UNAVAILABLE: no judged plan to apply")
        workspace = self.workspace()
        self.saved_plan.write(workspace.run_root, self._plan_path(), workspace.path / LOCK_FILE)
        return self.saved_plan

    def show_saved_plan(self) -> dict:
        """The plan's JSON, read back with no credentials, no backend and no repository:
        only the plan, its lock file and providers verified against it (trusted_show)."""
        saved = self._restore()
        cli_path = self.workspace().path.parent / f"{self.workspace().path.name}.tfrc"
        trusted_show.prepare(self.workspace().path, saved.lock_file, cli_path)
        self._trusted_init(trusted_show.ReadBackEngine(self.engine, cli_path))
        saved.check_file(self._plan_path())
        return {"plan": self.engine.plan_json(self.params, self.workspace())}

    def _trusted_init(self, engine) -> dict:
        return _checked(run_action(engine, self.params, "init_trusted", self.binaries))

    def apply_saved_plan(self) -> dict:
        """Init, then apply exactly the judged plan; PolicyRefused on any mismatch."""
        saved = self._restore()
        self._execute("init")
        derived = self.engine.plan_json(self.params, self.workspace())
        saved.check(self._plan_path(), derived)
        applied = saved.applied(self._plan_path(), derived)  # the dispatcher checks it again
        return self._execute("apply") | {"applied_plan": applied}

    def execute_destroy(self) -> dict:
        return self._execute("destroy")

    def execute_drift(self) -> dict:
        """Read-only: rc 0 in sync, rc 2 drift; both are valid outcomes."""
        return self._execute("drift", ok_codes=(0, 2))
