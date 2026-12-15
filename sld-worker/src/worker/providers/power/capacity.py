# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Resources powered off by scaling to zero: Auto Scaling groups, ECS services and EKS
node groups. The live capacity is saved first so power on restores it exactly; with
nothing saved, power on uses what the state declares."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from src.worker.providers.power.resource import Clients, Outcome, Resource


@dataclass(frozen=True)
class Capacity:
    service: str
    scaled: tuple[str, ...]  # the values set to 0, saved and restored
    read: Callable[[Any, dict], dict]  # live values (may include more, e.g. max_size)
    write: Callable[[Any, dict, dict], object]
    declared: Callable[[dict], dict]

    def off(self, clients: Clients, resource: Resource) -> Outcome:
        client, attrs = clients(self.service, resource.region), resource.attributes
        current = self.read(client, attrs)
        saved = {key: current[key] for key in self.scaled}
        if not any(saved.values()):
            return Outcome("already_off")  # nothing saved: a 0 never overwrites a value
        self.write(client, attrs, current | dict.fromkeys(self.scaled, 0))
        return Outcome("scaled_to_zero", saved)

    def on(self, clients: Clients, resource: Resource, saved: dict | None) -> Outcome:
        client, attrs = clients(self.service, resource.region), resource.attributes
        wanted = {k: int(v) for k, v in (saved or self.declared(attrs)).items() if k in self.scaled}
        if not any(wanted.values()):
            return Outcome("failed: no capacity to restore")
        current = self.read(client, attrs)
        if all(current.get(k) == v for k, v in wanted.items()):
            return Outcome("already_on")
        self.write(client, attrs, current | wanted)
        return Outcome("restored")


def _asg_read(asg, attrs: dict) -> dict:
    name = attrs.get("name") or attrs.get("id")
    group = asg.describe_auto_scaling_groups(AutoScalingGroupNames=[name])["AutoScalingGroups"][0]
    return {"min_size": group["MinSize"], "desired_capacity": group["DesiredCapacity"]}


def _asg_write(asg, attrs: dict, values: dict) -> None:
    asg.update_auto_scaling_group(
        AutoScalingGroupName=attrs.get("name") or attrs.get("id"),
        MinSize=values["min_size"],
        DesiredCapacity=values["desired_capacity"],
    )


ASG = Capacity(
    "autoscaling",
    ("min_size", "desired_capacity"),
    _asg_read,
    _asg_write,
    lambda a: {k: a.get(k) or 0 for k in ("min_size", "desired_capacity")},
)


def _ecs_read(ecs, attrs: dict) -> dict:
    found = ecs.describe_services(cluster=attrs.get("cluster"), services=[attrs.get("name")])
    return {"desired_count": found["services"][0]["desiredCount"]}


ECS_SERVICE = Capacity(
    "ecs",
    ("desired_count",),
    _ecs_read,
    lambda ecs, a, v: ecs.update_service(
        cluster=a.get("cluster"), service=a.get("name"), desiredCount=v["desired_count"]
    ),
    lambda a: {"desired_count": a.get("desired_count") or 0},
)


def _eks_read(eks, attrs: dict) -> dict:
    group = eks.describe_nodegroup(
        clusterName=attrs.get("cluster_name"), nodegroupName=attrs.get("node_group_name")
    )["nodegroup"]["scalingConfig"]
    return {
        "min_size": group["minSize"],
        "desired_size": group["desiredSize"],
        "max_size": group["maxSize"],
    }


def _eks_write(eks, attrs: dict, values: dict) -> None:
    eks.update_nodegroup_config(
        clusterName=attrs.get("cluster_name"),
        nodegroupName=attrs.get("node_group_name"),
        scalingConfig={
            "minSize": values["min_size"],
            "desiredSize": values["desired_size"],
            "maxSize": values["max_size"],  # EKS needs maxSize >= 1: it is kept as is
        },
    )


def _eks_declared(attrs: dict) -> dict:
    config = (attrs.get("scaling_config") or [{}])[0]
    return {k: config.get(k) or 0 for k in ("min_size", "desired_size")}


EKS_NODE_GROUP = Capacity("eks", ("min_size", "desired_size"), _eks_read, _eks_write, _eks_declared)
