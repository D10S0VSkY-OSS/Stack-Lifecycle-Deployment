# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What an inventory may list, per provider: a plain key the caller picks and the policy
engine's resource type behind it. Nothing else of the policy comes from the caller, so a
listing can never filter through a URL, act or run anywhere but in a dry run."""

from src.shared_kernel.domain.errors import NotFoundError

RESOURCES: dict[str, dict[str, str]] = {
    "aws": {
        "instances": "aws.ec2",
        "disks": "aws.ebs",
        "buckets": "aws.s3",
        "databases": "aws.rds",
        "functions": "aws.lambda",
        "load-balancers": "aws.app-elb",
        "firewalls": "aws.security-group",
        "networks": "aws.vpc",
        "kubernetes": "aws.eks",
        "users": "aws.iam-user",
    },
    "gcp": {
        "instances": "gcp.instance",
        "disks": "gcp.disk",
        "buckets": "gcp.bucket",
        "databases": "gcp.sql-instance",
        "functions": "gcp.function",
        "firewalls": "gcp.firewall",
        "networks": "gcp.vpc",
        "kubernetes": "gcp.gke-cluster",
        "users": "gcp.service-account",
    },
    "azure": {
        "instances": "azure.vm",
        "disks": "azure.disk",
        "buckets": "azure.storage",
        "databases": "azure.sqlserver",
        "functions": "azure.webapp",
        "firewalls": "azure.networksecuritygroup",
        "networks": "azure.vnet",
        "kubernetes": "azure.aks",
        "public-ips": "azure.publicip",
    },
}


def resource_type(provider: str, key: str) -> str:
    """The engine's resource type for a listable key, or 404."""
    found = RESOURCES.get(provider, {}).get(key)
    if found is None:
        raise NotFoundError(f"{provider} has no listable resource {key!r}", "INVENTORY_RESOURCE")
    return found
