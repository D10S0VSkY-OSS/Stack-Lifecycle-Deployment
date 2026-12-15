# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Power off and on: one adapter per type, exact restore, idempotency, nothing else touched."""

from unittest.mock import MagicMock

import pytest

from src.worker.application import power
from src.worker.domain.entities.worker import DeployParams
from src.worker.providers.power import ADAPTERS
from src.worker.providers.power.resource import Resource


def _ec2(state: str) -> MagicMock:
    ec2 = MagicMock()
    ec2.describe_instances.return_value = {
        "Reservations": [{"Instances": [{"State": {"Name": state}}]}]
    }
    return ec2


def _asg(min_size: int, desired: int) -> MagicMock:
    asg = MagicMock()
    group = {"MinSize": min_size, "DesiredCapacity": desired}
    asg.describe_auto_scaling_groups.return_value = {"AutoScalingGroups": [group]}
    return asg


def _clients(client):
    return lambda service, region: client


INSTANCE = Resource("aws_instance.web", "aws_instance", "i-1", {"arn": "arn:aws:ec2:eu-west-1:1:x"})
GROUP = Resource("aws_autoscaling_group.g", "aws_autoscaling_group", "g", {"name": "g"})


def test_ec2_stops_and_starts():
    running = _ec2("running")
    assert ADAPTERS["aws_instance"].off(_clients(running), INSTANCE).result == "stopped"
    running.stop_instances.assert_called_once_with(InstanceIds=["i-1"])
    stopped = _ec2("stopped")
    assert ADAPTERS["aws_instance"].on(_clients(stopped), INSTANCE, None).result == "started"
    stopped.start_instances.assert_called_once_with(InstanceIds=["i-1"])


def test_ec2_is_idempotent():
    stopped, running = _ec2("stopped"), _ec2("running")
    assert ADAPTERS["aws_instance"].off(_clients(stopped), INSTANCE).result == "already_off"
    assert ADAPTERS["aws_instance"].on(_clients(running), INSTANCE, None).result == "already_on"
    stopped.stop_instances.assert_not_called()
    running.start_instances.assert_not_called()


def test_region_comes_from_the_arn():
    assert INSTANCE.region == "eu-west-1"
    assert GROUP.region is None


@pytest.mark.parametrize(
    ("kind", "attributes", "describe", "answer", "stop"),
    [
        (
            "aws_db_instance",
            {"identifier": "db1"},
            "describe_db_instances",
            {"DBInstances": [{"DBInstanceStatus": "available"}]},
            "stop_db_instance",
        ),
        (
            "aws_rds_cluster",
            {"cluster_identifier": "c1"},
            "describe_db_clusters",
            {"DBClusters": [{"Status": "available"}]},
            "stop_db_cluster",
        ),
    ],
)
def test_rds_stops(kind, attributes, describe, answer, stop):
    rds = MagicMock()
    getattr(rds, describe).return_value = answer
    resource = Resource(f"{kind}.x", kind, "id", attributes)
    assert ADAPTERS[kind].off(_clients(rds), resource).result == "stopped"
    getattr(rds, stop).assert_called_once()


def test_asg_scales_to_zero_and_restores_exactly():
    asg = _asg(2, 3)
    off = ADAPTERS["aws_autoscaling_group"].off(_clients(asg), GROUP)
    assert (off.result, off.saved) == ("scaled_to_zero", {"min_size": 2, "desired_capacity": 3})
    asg.update_auto_scaling_group.assert_called_once_with(
        AutoScalingGroupName="g", MinSize=0, DesiredCapacity=0
    )
    zero = _asg(0, 0)
    back = ADAPTERS["aws_autoscaling_group"].on(_clients(zero), GROUP, off.saved)
    assert back.result == "restored"
    zero.update_auto_scaling_group.assert_called_once_with(
        AutoScalingGroupName="g", MinSize=2, DesiredCapacity=3
    )


def test_a_second_power_off_saves_nothing():
    zero = _asg(0, 0)
    again = ADAPTERS["aws_autoscaling_group"].off(_clients(zero), GROUP)
    assert (again.result, again.saved) == ("already_off", None)
    zero.update_auto_scaling_group.assert_not_called()


def test_power_on_without_saved_values_uses_the_declared_ones():
    declared = Resource("aws_autoscaling_group.g", "aws_autoscaling_group", "g",
                        {"name": "g", "min_size": 1, "desired_capacity": 1})  # fmt: skip
    zero = _asg(0, 0)
    assert ADAPTERS["aws_autoscaling_group"].on(_clients(zero), declared, None).result == "restored"
    zero.update_auto_scaling_group.assert_called_once_with(
        AutoScalingGroupName="g", MinSize=1, DesiredCapacity=1
    )


def test_ecs_and_eks_scale_to_zero():
    ecs = MagicMock()
    ecs.describe_services.return_value = {"services": [{"desiredCount": 4}]}
    service = Resource("aws_ecs_service.s", "aws_ecs_service", "arn", {"cluster": "c", "name": "s"})
    assert ADAPTERS["aws_ecs_service"].off(_clients(ecs), service).saved == {"desired_count": 4}
    ecs.update_service.assert_called_once_with(cluster="c", service="s", desiredCount=0)
    eks = MagicMock()
    eks.describe_nodegroup.return_value = {
        "nodegroup": {"scalingConfig": {"minSize": 1, "desiredSize": 2, "maxSize": 5}}
    }
    group = Resource("aws_eks_node_group.n", "aws_eks_node_group", "c:n",
                     {"cluster_name": "c", "node_group_name": "n"})  # fmt: skip
    assert ADAPTERS["aws_eks_node_group"].off(_clients(eks), group).saved == {
        "min_size": 1,
        "desired_size": 2,
    }
    eks.update_nodegroup_config.assert_called_once_with(
        clusterName="c",
        nodegroupName="n",
        scalingConfig={"minSize": 0, "desiredSize": 0, "maxSize": 5},
    )


STATE = {
    "resources": [
        {"mode": "managed", "type": "aws_instance", "name": "web",
         "instances": [{"attributes": {"id": "i-1"}}]},
        {"mode": "managed", "type": "aws_s3_bucket", "name": "b",
         "instances": [{"attributes": {"id": "bucket"}}]},
        {"mode": "managed", "type": "aws_db_instance", "name": "member",
         "instances": [{"attributes": {"id": "db", "cluster_identifier": "c1"}}]},
        {"mode": "data", "type": "aws_ami", "name": "a", "instances": [{"attributes": {}}]},
    ]
}  # fmt: skip


def _params(**extra) -> DeployParams:
    return DeployParams(
        git_repo="r", name="d", stack_name="aws-s", environment="dev", squad="sq",
        branch="main", iac_type="terraform", version="1.5.0", secreto={},
        workspace_id="ws", state_key="k", **extra,
    )  # fmt: skip


def _run(monkeypatch, client, action="power_off", **extra) -> dict:
    monkeypatch.setattr(power.remote_state, "read_state", lambda key, token: STATE)
    monkeypatch.setattr(power, "job_credentials", lambda params: {"AWS_ACCESS_KEY_ID": "AK"})
    monkeypatch.setattr(power, "aws_clients", lambda params, creds: _clients(client))
    monkeypatch.setattr(power, "unsecret", lambda *args: None)
    return power.run_power(_params(**extra), action, lambda *args: None)


def test_unsupported_types_are_reported_and_never_touched(monkeypatch):
    client = _ec2("running")
    found = _run(monkeypatch, client)
    by_address = {r["address"]: r["result"] for r in found["power"]["resources"]}
    assert by_address == {
        "aws_instance.web": "stopped",
        "aws_s3_bucket.b": "unsupported",
        "aws_db_instance.member": "unsupported",  # an Aurora member stops with its cluster
    }
    assert found["power"]["status"] == "off" and found["rc"] == 0
    client.stop_db_instance.assert_not_called()


def test_a_failure_is_partial_and_never_raises(monkeypatch):
    client = _ec2("running")
    client.stop_instances.side_effect = RuntimeError("throttled")
    found = _run(monkeypatch, client)
    assert found["power"]["status"] == "unknown" and found["rc"] == 1
    assert found["power"]["resources"][0]["result"] == "failed: RuntimeError"
    assert "throttled" not in str(found)


def test_missing_credentials_fail_each_resource_not_the_job(monkeypatch):
    params = _params()
    with pytest.raises(PermissionError, match="NO_CREDENTIALS"):
        power.aws_clients(params, {})


def test_status_of():
    assert power.status_of("power_off", ["stopped", "failed: x"]) == "partial"
    assert power.status_of("power_on", ["started", "unsupported"]) == "on"
    assert power.status_of("power_on", ["unsupported"]) == "unknown"


def test_addresses_match_terraform():
    state = {"resources": [{"module": "module.app", "type": "aws_instance", "name": "w",
                            "instances": [{"index_key": "a", "attributes": {"id": "i"}}]}]}  # fmt: skip
    assert power.resources_of(state)[0].address == 'module.app.aws_instance.w["a"]'


def test_a_tenant_endpoint_is_refused_unless_the_operator_allows_it(monkeypatch):
    monkeypatch.delenv("SLD_POWER_ENDPOINT_ALLOWLIST", raising=False)
    creds = {"AWS_ACCESS_KEY_ID": "AK", "AWS_SECRET_ACCESS_KEY": "s",
             "AWS_ENDPOINT_URL": "http://169.254.169.254:80"}  # fmt: skip
    with pytest.raises(PermissionError, match="ENDPOINT_NOT_ALLOWED"):
        power.aws_clients(_params(), creds)
    monkeypatch.setenv("SLD_POWER_ENDPOINT_ALLOWLIST", "localstack:4566")
    with pytest.raises(PermissionError, match="ENDPOINT_NOT_ALLOWED"):
        power.aws_clients(_params(), creds)
    allowed = creds | {"AWS_ENDPOINT_URL": "http://localstack:4566"}
    client = power.aws_clients(_params(), allowed)("ec2", "us-east-1")
    assert client.meta.endpoint_url == "http://localstack:4566"


def test_a_refused_endpoint_fails_each_resource_with_a_code_only(monkeypatch):
    monkeypatch.delenv("SLD_POWER_ENDPOINT_ALLOWLIST", raising=False)
    monkeypatch.setattr(power.remote_state, "read_state", lambda key, token: STATE)
    creds = {"AWS_ACCESS_KEY_ID": "AK", "AWS_ENDPOINT_URL": "http://10.0.0.1:9000/secret"}
    monkeypatch.setattr(power, "job_credentials", lambda params: creds)
    monkeypatch.setattr(power, "unsecret", lambda *args: None)
    found = power.run_power(_params(), "power_off", lambda *args: None)
    assert found["power"]["resources"][0]["result"] == "failed: ENDPOINT_NOT_ALLOWED"
    assert "10.0.0.1" not in str(found)


def test_a_cloud_error_reports_its_code_not_its_text():
    from botocore.exceptions import ClientError

    error = ClientError({"Error": {"Code": "IncorrectInstanceState", "Message": "x"}}, "Stop")
    assert power._failure(error) == "failed: IncorrectInstanceState"
    assert power._failure(RuntimeError("secret text")) == "failed: RuntimeError"
