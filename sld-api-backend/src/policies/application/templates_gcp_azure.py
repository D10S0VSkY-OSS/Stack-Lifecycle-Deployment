# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Built-in GCP and Azure policy templates, same shape as the AWS ones in templates.py.
Each one passed `custodian validate` in the scan worker image (compiled in enforce mode)."""


def _template(name, description, category, provider, resource, filters, enforce=()):
    capability = "manage_security" if category == "security" else "manage_billing"
    return {
        "name": name,
        "description": description,
        "category": category,
        "provider": provider,
        "resource": resource,
        "min_capability": capability,
        "supports_enforce": bool(enforce),
        "param_schema": {},
        "build": lambda p: {"filters": list(filters), "enforce_actions": list(enforce)},
    }


_PUBLIC_MEMBERS = ["allUsers", "allAuthenticatedUsers"]

GCP_TEMPLATES = {
    "gcp-public-bucket": _template(
        "Public Cloud Storage buckets",
        "Buckets readable by anyone on the internet (allUsers or allAuthenticatedUsers).",
        "security",
        "gcp",
        "gcp.bucket",
        [
            {
                "type": "iam-policy",
                "doc": {
                    "key": "bindings[*].members[]",
                    "op": "intersect",
                    "value": _PUBLIC_MEMBERS,
                },
            }
        ],
    ),
    "gcp-open-firewall": _template(
        "Firewall rules open to the world",
        "Ingress rules that accept traffic from 0.0.0.0/0.",
        "security",
        "gcp",
        "gcp.firewall",
        [
            {"type": "value", "key": "direction", "value": "INGRESS"},
            {"type": "value", "key": "sourceRanges", "op": "contains", "value": "0.0.0.0/0"},
        ],
        [{"type": "delete"}],
    ),
    "gcp-stopped-instances": _template(
        "Stopped Compute Engine instances",
        "Instances in TERMINATED state: their disks and reserved IPs still cost money.",
        "cost",
        "gcp",
        "gcp.instance",
        [{"type": "value", "key": "status", "value": "TERMINATED"}],
    ),
    "gcp-unattached-disks": _template(
        "Unattached persistent disks",
        "Disks not attached to any instance that still cost money.",
        "cost",
        "gcp",
        "gcp.disk",
        [{"type": "value", "key": "users", "value": "absent"}],
        [{"type": "delete"}],
    ),
    "gcp-unused-addresses": _template(
        "Reserved but unused IP addresses",
        "Static addresses in RESERVED state, billed while nobody uses them.",
        "cost",
        "gcp",
        "gcp.loadbalancer-address",
        [{"type": "value", "key": "status", "value": "RESERVED"}],
        [{"type": "delete"}],
    ),
}

AZURE_TEMPLATES = {
    "azure-public-storage": _template(
        "Storage accounts allowing public blob access",
        "Storage accounts where blobs can be made readable by anyone.",
        "security",
        "azure",
        "azure.storage",
        [{"type": "value", "key": "properties.allowBlobPublicAccess", "value": True}],
    ),
    "azure-open-ssh-rdp": _template(
        "Network security groups open to the world (SSH/RDP)",
        "NSGs allowing inbound SSH or RDP from any source.",
        "security",
        "azure",
        "azure.networksecuritygroup",
        [
            {
                "type": "ingress",
                "ports": "22,3389",
                "match": "any",
                "access": "Allow",
                "source": "*",
            }
        ],  # fmt: skip
    ),
    "azure-stopped-vms": _template(
        "Stopped but not deallocated VMs",
        "VMs that are stopped but still allocated: compute is still billed.",
        "cost",
        "azure",
        "azure.vm",
        [
            {
                "type": "instance-view",
                "key": "statuses[].code",
                "op": "in",
                "value_type": "swap",
                "value": "PowerState/stopped",
            }
        ],  # fmt: skip
        [{"type": "stop"}],
    ),
    "azure-unattached-disks": _template(
        "Unattached managed disks",
        "Managed disks not attached to any VM that still cost money.",
        "cost",
        "azure",
        "azure.disk",
        [{"type": "value", "key": "properties.diskState", "value": "Unattached"}],
        [{"type": "delete"}],
    ),
    "azure-unused-public-ips": _template(
        "Unassociated public IP addresses",
        "Public IPs not attached to any resource, billed while unused.",
        "cost",
        "azure",
        "azure.publicip",
        [{"type": "value", "key": "properties.ipConfiguration", "value": "absent"}],
        [{"type": "delete"}],
    ),
}
