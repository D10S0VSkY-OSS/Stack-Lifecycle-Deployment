# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Output references in deploy variables: types kept, fail closed, read as the job's user."""

import uuid

import pytest
from fastapi import HTTPException

from src.deploy.domain import output_refs as refs
from src.deploy.infrastructure.output_refs import with_outputs
from src.shared.contracts.tasks import DeployParams
from src.tenancy.infrastructure.models import WorkspaceRow
from src.tenancy.infrastructure.v1_scope import bind_workspace
from src.workflows.application.deploy_step import _resolve_output_tokens
from test_unit.test_v2_deployments import deployment  # noqa: F401  (fixture)

OUTPUTS = {
    "subnets": {"value": ["a", "b"]},
    "vpc_id": {"value": "vpc-1"},
    "port": {"value": 5432},
    "password": {"value": "hunter2", "sensitive": True},
}


class State:
    def read(self, _key):
        return {"outputs": OUTPUTS}


def _lookup(_src, name):
    return refs.from_outputs(OUTPUTS, "d")(_src, name)


def test_a_whole_reference_keeps_the_type_and_text_embeds_it():
    value = {
        "subnets": "${deployments.7.outputs.subnets}",
        "url": "db:${deployments.7.outputs.port}/${deployments.7.outputs.vpc_id}",
        "nested": ["${deployments.7.outputs.port}"],
    }
    assert refs.sources(value, refs.DEPLOYMENT_REF) == {"7"}
    assert refs.substitute(value, refs.DEPLOYMENT_REF, _lookup) == {
        "subnets": ["a", "b"],
        "url": "db:5432/vpc-1",
        "nested": [5432],
    }


@pytest.mark.parametrize("name", ["password", "missing"])
def test_sensitive_or_missing_outputs_never_resolve(name):
    with pytest.raises(refs.UnresolvedReferenceError):
        refs.substitute(f"${{deployments.7.outputs.{name}}}", refs.DEPLOYMENT_REF, _lookup)


def test_workflow_steps_keep_types_and_fail_on_unknown_outputs():
    upstream = {"net": {"subnets": ["a"], "vpc_id": "vpc-1"}}
    assert _resolve_output_tokens({"s": "${net.outputs.subnets}"}, upstream) == {"s": ["a"]}
    with pytest.raises(refs.UnresolvedReferenceError):
        _resolve_output_tokens("${net.outputs.nope}", upstream)


def _params(user, variables):
    return DeployParams.model_construct(
        user=user, variables=variables, stack_name="vpc", variables_file=""
    )


@pytest.fixture
def bound(sqlite_db, deployment):  # noqa: F811
    bind_workspace(sqlite_db, sqlite_db.query(WorkspaceRow).filter_by(slug="acme").one().id)
    return sqlite_db


def test_the_owner_reads_another_deployments_outputs(bound, deployment):  # noqa: F811
    ref = f"${{deployments.{deployment.id}.outputs.subnets}}"
    params = with_outputs(bound, _params("alice", {"subnets": ref, "keep": 1}), State())
    assert params.variables == {"subnets": ["a", "b"], "keep": 1}


def test_a_member_without_read_where_it_lives_is_refused(bound, deployment):  # noqa: F811
    ref = f"${{deployments.{deployment.id}.outputs.vpc_id}}"
    with pytest.raises(HTTPException) as refused:
        with_outputs(bound, _params("bob", {"vpc": ref}), State())
    assert refused.value.status_code == 422


def test_a_deployment_of_another_workspace_is_not_readable(bound, deployment):  # noqa: F811
    bind_workspace(bound, uuid.uuid4())
    ref = f"${{deployments.{deployment.id}.outputs.vpc_id}}"
    with pytest.raises(HTTPException):
        with_outputs(bound, _params("alice", {"vpc": ref}), State())


def test_variables_without_references_are_left_alone(bound):
    params = _params("nobody", {"a": "${var.x}"})
    assert with_outputs(bound, params, State()) is params


@pytest.mark.parametrize(
    "value, upstream",
    [
        ("${net.outputs.id}", {"net": {"id": "${deployments.1.outputs.password}"}}),
        ("${deployments.1.outputs.${net.outputs.n}}", {"net": {"n": "password"}}),
        ("${${net.outputs.p}.1.outputs.password}", {"net": {"p": "deployments"}}),
    ],
)
def test_a_step_output_cannot_form_a_deployment_reference(value, upstream):
    with pytest.raises(refs.UnresolvedReferenceError):
        _resolve_output_tokens(value, upstream)


def test_only_an_author_who_reads_the_source_may_save_a_reference(bound, deployment):  # noqa: F811
    from src.deploy.infrastructure.output_refs import unreadable_refs, user_reader
    from src.users.infrastructure.models import User

    workspace_id = bound.query(WorkspaceRow).filter_by(slug="acme").one().id
    variables = {"vpc": f"${{deployments.{deployment.id}.outputs.vpc_id}}"}
    alice, bob = (bound.query(User).filter_by(username=n).one() for n in ("alice", "bob"))
    assert unreadable_refs(bound, workspace_id, variables, user_reader(bound, alice)) == []
    assert unreadable_refs(bound, workspace_id, variables, user_reader(bound, bob))
