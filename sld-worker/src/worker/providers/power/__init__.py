# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""One power adapter per supported terraform type (the API keeps the same list in
sld-api-backend/src/deploy/domain/power.py). Anything else is never touched."""

from src.worker.providers.power.capacity import ASG, ECS_SERVICE, EKS_NODE_GROUP
from src.worker.providers.power.lifecycle import DB_CLUSTER, DB_INSTANCE, EC2_INSTANCE

ADAPTERS = {
    "aws_instance": EC2_INSTANCE,
    "aws_db_instance": DB_INSTANCE,
    "aws_rds_cluster": DB_CLUSTER,
    "aws_autoscaling_group": ASG,
    "aws_ecs_service": ECS_SERVICE,
    "aws_eks_node_group": EKS_NODE_GROUP,
}
