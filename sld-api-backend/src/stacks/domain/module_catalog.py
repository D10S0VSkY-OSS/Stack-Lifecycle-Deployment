# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The official Terraform modules offered by default: the registry namespaces each cloud
keeps itself (or the de facto ones), and a short list to start from."""

from dataclasses import dataclass

OFFICIAL_NAMESPACES = frozenset(
    {"terraform-google-modules", "GoogleCloudPlatform", "terraform-aws-modules", "Azure"}
)


@dataclass(frozen=True)
class Suggestion:
    cloud: str
    source: str
    purpose: str


CATALOG = tuple(
    Suggestion(*row)
    for row in (
        ("gcp", "terraform-google-modules/project-factory/google", "A project with its services"),
        ("gcp", "terraform-google-modules/network/google", "Private network and subnets"),
        ("gcp", "terraform-google-modules/cloud-storage/google", "Storage buckets"),
        (
            "gcp",
            "terraform-google-modules/cloud-storage/google//modules/simple_bucket",
            "One storage bucket",
        ),
        (
            "gcp",
            "terraform-google-modules/vm/google//modules/compute_instance",
            "Virtual machines (needs an instance template)",
        ),
        (
            "gcp",
            "terraform-google-modules/vm/google//modules/instance_template",
            "Template of a virtual machine",
        ),
        (
            "gcp",
            "terraform-google-modules/sql-db/google//modules/postgresql",
            "PostgreSQL database",
        ),
        ("gcp", "terraform-google-modules/sql-db/google//modules/mysql", "MySQL database"),
        ("gcp", "GoogleCloudPlatform/cloud-run/google//modules/v2", "Web service in containers"),
        ("gcp", "terraform-google-modules/kubernetes-engine/google", "Kubernetes cluster"),
        ("gcp", "terraform-google-modules/service-accounts/google", "Service accounts"),
        ("aws", "terraform-aws-modules/vpc/aws", "Private network and subnets"),
        ("aws", "terraform-aws-modules/s3-bucket/aws", "Storage bucket"),
        ("aws", "terraform-aws-modules/ec2-instance/aws", "Virtual machine"),
        ("aws", "terraform-aws-modules/rds/aws", "Relational database"),
        ("aws", "terraform-aws-modules/lambda/aws", "Function"),
        ("aws", "terraform-aws-modules/eks/aws", "Kubernetes cluster"),
        ("azure", "Azure/avm-res-network-virtualnetwork/azurerm", "Private network and subnets"),
        ("azure", "Azure/avm-res-storage-storageaccount/azurerm", "Storage account"),
        ("azure", "Azure/avm-res-compute-virtualmachine/azurerm", "Virtual machine"),
    )
)
