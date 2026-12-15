# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Resources that stop and start: EC2 instances, RDS instances, Aurora clusters."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from src.worker.providers.power.resource import Clients, Outcome, Resource

OFF_STATES = frozenset({"stopped", "stopping"})
ON_STATES = frozenset({"running", "pending", "available", "starting"})


@dataclass(frozen=True)
class Lifecycle:
    service: str
    ident: Callable[[Resource], str]
    status: Callable[[Any, str], str]
    stop: Callable[[Any, str], object]
    start: Callable[[Any, str], object]

    def off(self, clients: Clients, resource: Resource) -> Outcome:
        client, ident = clients(self.service, resource.region), self.ident(resource)
        if self.status(client, ident) in OFF_STATES:
            return Outcome("already_off")
        self.stop(client, ident)
        return Outcome("stopped")

    def on(self, clients: Clients, resource: Resource, _saved: dict | None) -> Outcome:
        client, ident = clients(self.service, resource.region), self.ident(resource)
        if self.status(client, ident) in ON_STATES:
            return Outcome("already_on")
        self.start(client, ident)
        return Outcome("started")


def _ec2_status(ec2, ident: str) -> str:
    found = ec2.describe_instances(InstanceIds=[ident])["Reservations"][0]["Instances"][0]
    return found["State"]["Name"]


EC2_INSTANCE = Lifecycle(
    "ec2",
    lambda r: r.id,
    _ec2_status,
    lambda ec2, i: ec2.stop_instances(InstanceIds=[i]),
    lambda ec2, i: ec2.start_instances(InstanceIds=[i]),
)

DB_INSTANCE = Lifecycle(
    "rds",
    # provider v5 keeps the name in `identifier` and a resource id in `id`
    lambda r: str(r.attributes.get("identifier") or r.id),
    lambda rds, i: rds.describe_db_instances(DBInstanceIdentifier=i)["DBInstances"][0][
        "DBInstanceStatus"
    ],
    lambda rds, i: rds.stop_db_instance(DBInstanceIdentifier=i),
    lambda rds, i: rds.start_db_instance(DBInstanceIdentifier=i),
)

DB_CLUSTER = Lifecycle(
    "rds",
    lambda r: str(r.attributes.get("cluster_identifier") or r.id),
    lambda rds, i: rds.describe_db_clusters(DBClusterIdentifier=i)["DBClusters"][0]["Status"],
    lambda rds, i: rds.stop_db_cluster(DBClusterIdentifier=i),
    lambda rds, i: rds.start_db_cluster(DBClusterIdentifier=i),
)
