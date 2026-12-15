# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A gated container deploy: plan step, the dispatcher's verdict, then the apply step."""

import base64
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.worker.application import jobs, saved_plan
from src.worker.application.pipeline import Pipeline
from src.worker.application.policy_gate import PolicyRefused
from src.worker.application.saved_plan import SavedPlan, digest, json_digest
from src.worker.domain.interfaces.engine import Workspace
from src.worker.runners import container, gated_deploy, job_main

WS = "11111111-1111-1111-1111-111111111111"
PLAN = {"resource_changes": [{"type": "aws_s3_bucket"}]}
CONTENT = b"PK\x03\x04 a saved plan"


class _Params(SimpleNamespace):
    def model_copy(self, update):
        return _Params(**(vars(self) | update))


def _params(iac_type="terraform"):
    return _Params(
        name="d", stack_name="s", iac_type=iac_type, squad="p", project_id="", environment="e",
        environment_id="", cloud_account_id="acct", user="u", policy_gate="v1", workspace_id=WS,
        task_id="t1", secreto={"k": "v"}, state_token="tok", variables={"db_password": "x"},
    )  # fmt: skip


def _staged(content=CONTENT):
    return {"plan_file": base64.b64encode(content).decode(), "lock_file": ""}


class _Stages:
    def __init__(self, staged, shown=None):
        self.staged, self.calls = staged, []
        self.answers = {jobs.PLAN_STAGE: staged, jobs.SHOW_STAGE: shown or {"plan": PLAN}}

    def __call__(self, task, params, progress, extra):
        self.calls.append((task, params, extra))
        answer = self.answers.get(task) or _applied(extra)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _applied(extra):
    """An honest apply step reports the judged file and JSON back."""
    judged = extra["saved_plan"] if extra else {}
    seen = {"sha256": judged.get("sha256"), "plan_digest": judged.get("plan_digest")}
    return {"rc": 0, "command": "apply", "applied_plan": seen}


def _deny(document):
    raise PolicyRefused("POLICY_DENIED: public bucket")


def _down(document):
    raise PolicyRefused("POLICY_UNAVAILABLE: the policy engine does not answer")


@pytest.mark.parametrize("gate", [_deny, _down])
def test_no_apply_step_starts_when_the_gate_refuses(monkeypatch, gate):
    monkeypatch.setattr(gated_deploy, "opa_gate", gate)
    stages = _Stages(_staged())
    with pytest.raises(PolicyRefused):
        gated_deploy.gated_deploy(stages, _params(), lambda *a: None)
    assert [task for task, *_ in stages.calls] == [jobs.PLAN_STAGE, jobs.SHOW_STAGE]


@pytest.mark.parametrize(
    "staged",
    [
        {"rc": 0},  # the job skipped the plan export
        {"plan_file": "not base64!"},
        _staged(content=b"x" * (saved_plan.MAX_PLAN_BYTES + 1)),
        container.JobOutputError("job output over the limit"),
    ],
)
def test_an_unreadable_plan_step_is_refused_without_asking_or_applying(monkeypatch, staged):
    asked = []
    monkeypatch.setattr(gated_deploy, "opa_gate", asked.append)
    stages = _Stages(staged)
    with pytest.raises(PolicyRefused, match="POLICY_UNAVAILABLE"):
        gated_deploy.gated_deploy(stages, _params(), lambda *a: None)
    assert not asked and len(stages.calls) == 1


@pytest.mark.parametrize("shown", [{"plan": [1]}, {"rc": 0}, container.JobOutputError("x")])
def test_an_unreadable_read_back_is_refused_before_asking(monkeypatch, shown):
    asked = []
    monkeypatch.setattr(gated_deploy, "opa_gate", asked.append)
    stages = _Stages(_staged(), shown)
    with pytest.raises(PolicyRefused, match="POLICY_UNAVAILABLE"):
        gated_deploy.gated_deploy(stages, _params(), lambda *a: None)
    assert not asked and len(stages.calls) == 2


def test_the_dispatcher_judges_the_credential_less_read_back_on_its_own_params(monkeypatch):
    asked = []
    monkeypatch.setattr(gated_deploy, "opa_gate", asked.append)
    forged = _staged() | {"plan": {"forged": 1}, "sha256": "forged", "_version": "forged"}
    stages = _Stages(forged)
    assert gated_deploy.gated_deploy(stages, _params(), lambda *a: None)["command"] == "apply"
    assert asked[0]["_version"] == "v1" and asked[0]["_workspace"] == WS
    assert asked[0]["phase"] == "plan" and asked[0]["plan"] == PLAN  # the plan job's ignored
    _, shown_params, shown_extra = stages.calls[1]
    assert shown_params.secreto == {} and shown_params.state_token == ""
    assert shown_params.variables == {} and shown_params.cloud_account_id == ""
    assert shown_extra["saved_plan"]["sha256"] == digest(CONTENT)
    task, _, extra = stages.calls[2]
    assert task == jobs.APPLY_STAGE
    assert extra["saved_plan"]["sha256"] == digest(CONTENT)
    assert extra["saved_plan"]["plan_digest"] == json_digest(PLAN)


def test_an_engine_without_a_saved_plan_is_judged_before_its_one_container(monkeypatch):
    asked = []
    monkeypatch.setattr(gated_deploy, "opa_gate", asked.append)
    stages = _Stages(None)
    gated_deploy.gated_deploy(stages, _params("pulumi"), lambda *a: None)
    assert asked[0]["plan"] is None
    ((task, params, _),) = stages.calls
    assert task == "pipeline Deploy" and params.policy_gate == ""
    monkeypatch.setattr(gated_deploy, "opa_gate", _deny)
    stages = _Stages(None)
    with pytest.raises(PolicyRefused):
        gated_deploy.gated_deploy(stages, _params("pulumi"), lambda *a: None)
    assert stages.calls == []


class _Engine:
    name, actions = "terraform", frozenset({"init", "apply"})

    def __init__(self, derived=PLAN):
        self.derived = derived

    def plan_json(self, params, workspace):
        return self.derived


def _apply_pipeline(tmp_path, saved, derived=PLAN, tamper=None):
    pipeline = Pipeline(params=SimpleNamespace(name="d"), engine=_Engine(derived), saved_plan=saved)
    pipeline.workspace = lambda: Workspace(tmp_path)
    ran = []

    def execute(action, ok_codes=(0,)):
        ran.append(action)
        if action == "init" and tamper:
            tamper(tmp_path / "d.tfplan")
        return {"rc": 0, "command": action}

    pipeline._execute = execute
    pipeline._trusted_init = lambda engine: ran.append("init_trusted") or {"rc": 0}
    return pipeline, ran


def _saved(content=CONTENT):
    return SavedPlan(content, digest(content), json_digest(PLAN), "# locks")


def test_the_apply_step_applies_the_judged_plan(tmp_path):
    pipeline, ran = _apply_pipeline(tmp_path, _saved())
    assert pipeline.apply_saved_plan()["command"] == "apply"
    assert ran == ["init", "apply"]
    assert (tmp_path / "d.tfplan").read_bytes() == CONTENT
    assert (tmp_path / ".terraform.lock.hcl").read_text() == "# locks"


@pytest.mark.parametrize(
    ("saved", "derived", "tamper"),
    [
        (SavedPlan(b"other", digest(CONTENT), json_digest(PLAN)), PLAN, None),  # swapped bytes
        (_saved(), PLAN, lambda path: path.write_bytes(b"rewritten")),  # changed on disk
        (_saved(), {"resource_changes": []}, None),  # the file says something else
        (None, PLAN, None),  # no judged plan at all
    ],
)
def test_a_tampered_plan_is_never_applied(tmp_path, saved, derived, tamper):
    pipeline, ran = _apply_pipeline(tmp_path, saved, derived, tamper)
    with pytest.raises(PolicyRefused):
        pipeline.apply_saved_plan()
    assert "apply" not in ran


def test_a_job_never_judges_itself():
    with pytest.raises(PolicyRefused, match="dispatcher"):
        job_main.no_gate_here({})


def test_the_saved_plan_round_trips_through_the_job_document():
    saved = _saved()
    assert SavedPlan.from_document(saved.to_document()) == saved


def test_the_plan_step_exports_the_file_and_locks(tmp_path):
    (tmp_path / "d.tfplan").write_bytes(CONTENT)
    (tmp_path / ".terraform.lock.hcl").write_text("# locks")
    pipeline = Pipeline(params=SimpleNamespace(name="d"), engine=_Engine())
    pipeline.workspace = lambda: Workspace(Path(tmp_path))
    saved = saved_plan.received(pipeline.export_plan())
    assert saved.content == CONTENT and saved.lock_file == "# locks"


def test_the_read_back_step_checks_the_file_and_shows_it_without_a_backend(tmp_path):
    pipeline, ran = _apply_pipeline(tmp_path, _saved())
    assert pipeline.show_saved_plan() == {"plan": PLAN} and ran == ["init_trusted"]
    assert "required_providers" in (tmp_path / "sld_providers.tf").read_text()
    pipeline, ran = _apply_pipeline(tmp_path, SavedPlan(b"other", digest(CONTENT), ""))
    with pytest.raises(PolicyRefused, match="PLAN_TAMPERED"):
        pipeline.show_saved_plan()


class _Process:
    def __init__(self, lines):
        self.stdin, self.stdout, self.returncode = io.StringIO(), io.StringIO("".join(lines)), 3

    def wait(self):
        return 3

    def poll(self):
        return 3


@pytest.mark.parametrize(
    ("line", "refusal"),
    [
        ("SLD_REFUSED PLAN_TAMPERED: the plan file differs\n", PolicyRefused),
        ("SLD_REFUSED POLICY_DENIED: a job cannot deny\n", RuntimeError),  # only the dispatcher
        ("plain failure\n", RuntimeError),
    ],
)
def test_a_refusal_inside_the_apply_container_reaches_the_task_as_one(monkeypatch, line, refusal):
    monkeypatch.setattr(container.subprocess, "Popen", lambda *a, **k: _Process([line]))
    monkeypatch.setattr(container.subprocess, "run", lambda *a, **k: None)
    runner = container.ContainerRunner(container.ContainerProfile(image="i"))
    with pytest.raises(refusal) as raised:
        runner._run_in("n", "net", b"{}", SimpleNamespace(task_id="t"), lambda *a: None)
    assert refusal is RuntimeError or str(raised.value).startswith("PLAN_TAMPERED")


def test_the_read_back_document_carries_no_credentials(monkeypatch):
    import json

    from src.worker.runners import job_document

    monkeypatch.setattr(job_document, "job_credentials", lambda p: pytest.fail("resolved"))
    params = gated_deploy.without_credentials(_params())
    fields = dict(vars(params))
    params.model_dump = lambda: fields
    document = json.loads(job_document.offline_document(jobs.SHOW_STAGE, params, {"x": 1}))
    assert document["env"] == {} and document["files"] == {} and document["x"] == 1
