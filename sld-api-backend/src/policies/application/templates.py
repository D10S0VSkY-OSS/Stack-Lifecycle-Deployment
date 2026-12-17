# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Built-in policy templates (cost / security / governance).

We never store raw policy YAML. Instead each template is a parameterized recipe
(filters + the destructive actions it *could* take) with a JSON-schema for its
params. A concrete Policy = template_key + params + mode; the compiler below
turns it into a policy document at run time, including destructive actions ONLY
when mode == "enforce" (and only for templates that support it).

The resource/filter/action names are the real policy-engine vocabulary — the
worker feeds the compiled document straight to the engine.

Each template has a `category` (cost | security | governance). The dashboard
surfaces them in two sections derived from the category: **security** policies
live under Security, everything else (cost + governance) under FinOps.
"""

from src.policies.application.templates_gcp_azure import AZURE_TEMPLATES, GCP_TEMPLATES

# category: cost | security | governance
# min_capability: which capability a user needs to run/enforce it
#   manage_billing (FinOps) | manage_security (Cybersecurity) | admin (Infra)
BUILTIN_TEMPLATES = {
    # ---------------------------------------------------------------- cost ---
    "aws-orphaned-ebs": {
        "name": "Orphaned EBS volumes",
        "description": "Unattached EBS volumes (state 'available') that still cost money.",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.ebs",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "State", "value": "available"}],
            "enforce_actions": [{"type": "delete"}],
        },
    },
    "aws-unattached-eip": {
        "name": "Unattached Elastic IPs",
        "description": "Allocated EIPs not associated to anything (AWS bills these).",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.elastic-ip",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "AssociationId", "value": "absent"}],
            "enforce_actions": [{"type": "release"}],
        },
    },
    "aws-old-ebs-snapshots": {
        "name": "Old EBS snapshots",
        "description": "EBS snapshots older than N days.",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.ebs-snapshot",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "days": {"type": "integer", "title": "Older than (days)", "default": 90, "minimum": 1}
        },
        "build": lambda p: {
            "filters": [{"type": "age", "days": int(p.get("days", 90)), "op": "ge"}],
            "enforce_actions": [{"type": "delete"}],
        },
    },
    "aws-stopped-ec2": {
        "name": "Long-stopped EC2 instances",
        "description": "EC2 instances in 'stopped' state — their EBS volumes still cost money.",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.ec2",
        "min_capability": "manage_billing",
        "supports_enforce": False,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "State.Name", "value": "stopped"}],
            "enforce_actions": [],
        },
    },
    "aws-idle-rds": {
        "name": "Idle RDS databases",
        "description": "RDS instances with ~0 connections over the last N days (likely unused).",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.rds",
        "min_capability": "manage_billing",
        "supports_enforce": False,
        "param_schema": {
            "days": {"type": "integer", "title": "Window (days)", "default": 14, "minimum": 1}
        },
        "build": lambda p: {
            "filters": [
                {
                    "type": "metrics",
                    "name": "DatabaseConnections",
                    "statistics": "Sum",
                    "days": int(p.get("days", 14)),
                    "value": 0,
                    "op": "equal",
                }
            ],
            "enforce_actions": [],
        },
    },
    "aws-old-rds-snapshots": {
        "name": "Old RDS snapshots",
        "description": "Manual RDS snapshots older than N days.",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.rds-snapshot",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "days": {"type": "integer", "title": "Older than (days)", "default": 120, "minimum": 1}
        },
        "build": lambda p: {
            "filters": [{"type": "age", "days": int(p.get("days", 120)), "op": "ge"}],
            "enforce_actions": [{"type": "delete"}],
        },
    },
    "aws-gp2-to-gp3": {
        "name": "Upgradeable gp2 EBS volumes",
        "description": "gp2 volumes that could move to cheaper/faster gp3.",
        "category": "cost",
        "provider": "aws",
        "resource": "aws.ebs",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [
                {"type": "value", "key": "VolumeType", "value": "gp2"},
                "modifyable",  # the engine refuses the action without it
            ],
            "enforce_actions": [{"type": "modify", "volume-type": "gp3"}],
        },
    },
    # ------------------------------------------------------------ security ---
    "aws-open-ssh-rdp": {
        "name": "Security groups open to the world (SSH/RDP)",
        "description": "Security groups allowing 0.0.0.0/0 ingress on ports 22 or 3389.",
        "category": "security",
        "provider": "aws",
        "resource": "aws.security-group",
        "min_capability": "manage_security",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "ingress", "Cidr": {"value": "0.0.0.0/0"}, "Ports": [22, 3389]}],
            "enforce_actions": [{"type": "remove-permissions", "ingress": "matched"}],
        },
    },
    "aws-sg-open-any-port": {
        "name": "Security groups open to the world (any port)",
        "description": "Security groups with 0.0.0.0/0 ingress on any port — overly permissive.",
        "category": "security",
        "provider": "aws",
        "resource": "aws.security-group",
        "min_capability": "manage_security",
        "supports_enforce": False,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "ingress", "Cidr": {"value": "0.0.0.0/0"}}],
            "enforce_actions": [],
        },
    },
    "aws-unencrypted-ebs": {
        "name": "Unencrypted EBS volumes",
        "description": "EBS volumes without encryption at rest (report only).",
        "category": "security",
        "provider": "aws",
        "resource": "aws.ebs",
        "min_capability": "manage_security",
        "supports_enforce": False,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "Encrypted", "value": False}],
            "enforce_actions": [],
        },
    },
    "aws-unencrypted-rds": {
        "name": "Unencrypted RDS databases",
        "description": "RDS instances without storage encryption at rest.",
        "category": "security",
        "provider": "aws",
        "resource": "aws.rds",
        "min_capability": "manage_security",
        "supports_enforce": False,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "StorageEncrypted", "value": False}],
            "enforce_actions": [],
        },
    },
    "aws-public-s3": {
        "name": "Public S3 buckets",
        "description": "S3 buckets with public ACL/grants. Enforce enables block-public-access.",
        "category": "security",
        "provider": "aws",
        "resource": "aws.s3",
        "min_capability": "manage_security",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "global-grants"}],
            "enforce_actions": [{"type": "set-public-block", "state": True}],
        },
    },
    "aws-rds-public": {
        "name": "Publicly accessible RDS",
        "description": "RDS instances reachable from the internet (PubliclyAccessible=true).",
        "category": "security",
        "provider": "aws",
        "resource": "aws.rds",
        "min_capability": "manage_security",
        "supports_enforce": True,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "value", "key": "PubliclyAccessible", "value": True}],
            "enforce_actions": [{"type": "set-public-access", "state": False}],
        },
    },
    "aws-iam-user-no-mfa": {
        "name": "IAM users without MFA",
        "description": "Console-enabled IAM users that have no MFA device (report only).",
        "category": "security",
        "provider": "aws",
        "resource": "aws.iam-user",
        "min_capability": "manage_security",
        "supports_enforce": False,
        "param_schema": {},
        "build": lambda p: {
            "filters": [{"type": "credential", "key": "mfa_active", "value": False}],
            "enforce_actions": [],
        },
    },
    "aws-iam-old-access-keys": {
        "name": "Stale IAM access keys",
        "description": "IAM access keys not rotated in over N days.",
        "category": "security",
        "provider": "aws",
        "resource": "aws.iam-user",
        "min_capability": "manage_security",
        "supports_enforce": False,
        "param_schema": {
            "days": {"type": "integer", "title": "Older than (days)", "default": 90, "minimum": 1}
        },
        "build": lambda p: {
            "filters": [
                {
                    "type": "credential",
                    "key": "access_keys.last_rotated",
                    "value_type": "age",
                    "op": "gt",
                    "value": int(p.get("days", 90)),
                }
            ],
            "enforce_actions": [],
        },
    },
    # ---------------------------------------------------------- governance ---
    "aws-untagged-ec2": {
        "name": "Untagged EC2 instances",
        "description": "EC2 instances missing a required tag (tagging governance / cost allocation).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.ec2",
        "min_capability": "manage_billing",
        "supports_enforce": False,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Environment"}
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Environment")): "absent"}],
            "enforce_actions": [],
        },
    },
    "aws-untagged-ebs": {
        "name": "Untagged EBS volumes",
        "description": "EBS volumes missing a required tag (cost allocation / ownership).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.ebs",
        "min_capability": "manage_billing",
        "supports_enforce": False,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Owner"}
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Owner")): "absent"}],
            "enforce_actions": [],
        },
    },
    "aws-untagged-s3": {
        "name": "Untagged S3 buckets",
        "description": "S3 buckets missing a required tag (cost allocation / ownership / data classification).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.s3",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Environment"},
            "value": {
                "type": "string",
                "title": "Tag value to apply (enforce)",
                "default": "unset",
            },
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Environment")): "absent"}],
            "enforce_actions": [
                {
                    "type": "tag",
                    "key": str(p.get("tag", "Environment")),
                    "value": str(p.get("value", "unset")),
                }
            ],
        },
    },
    "aws-untagged-rds": {
        "name": "Untagged RDS databases",
        "description": "RDS instances missing a required tag (cost allocation / ownership).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.rds",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Environment"},
            "value": {
                "type": "string",
                "title": "Tag value to apply (enforce)",
                "default": "unset",
            },
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Environment")): "absent"}],
            "enforce_actions": [
                {
                    "type": "tag",
                    "key": str(p.get("tag", "Environment")),
                    "value": str(p.get("value", "unset")),
                }
            ],
        },
    },
    "aws-untagged-lambda": {
        "name": "Untagged Lambda functions",
        "description": "Lambda functions missing a required tag (cost allocation / ownership).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.lambda",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Environment"},
            "value": {
                "type": "string",
                "title": "Tag value to apply (enforce)",
                "default": "unset",
            },
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Environment")): "absent"}],
            "enforce_actions": [
                {
                    "type": "tag",
                    "key": str(p.get("tag", "Environment")),
                    "value": str(p.get("value", "unset")),
                }
            ],
        },
    },
    "aws-untagged-elb": {
        "name": "Untagged load balancers (ALB/NLB)",
        "description": "Application/Network load balancers missing a required tag (cost allocation / ownership).",
        "category": "governance",
        "provider": "aws",
        "resource": "aws.app-elb",
        "min_capability": "manage_billing",
        "supports_enforce": True,
        "param_schema": {
            "tag": {"type": "string", "title": "Required tag key", "default": "Environment"},
            "value": {
                "type": "string",
                "title": "Tag value to apply (enforce)",
                "default": "unset",
            },
        },
        "build": lambda p: {
            "filters": [{"tag:" + str(p.get("tag", "Environment")): "absent"}],
            "enforce_actions": [
                {
                    "type": "tag",
                    "key": str(p.get("tag", "Environment")),
                    "value": str(p.get("value", "unset")),
                }
            ],
        },
    },
}

BUILTIN_TEMPLATES |= GCP_TEMPLATES | AZURE_TEMPLATES


# The account-scan checks each template answers, so a finding leads to the rule that fixes it.
SCAN_CHECKS = {
    "gcp-open-admin-ports": [
        "compute_firewall_ssh_access_from_the_internet_allowed",
        "compute_firewall_rdp_access_from_the_internet_allowed",
    ],
    "gcp-public-bucket": ["cloudstorage_bucket_public_access"],
    "azure-open-ssh-rdp": [
        "network_ssh_internet_access_restricted",
        "network_rdp_internet_access_restricted",
    ],
    "azure-public-storage": ["storage_blob_public_access_level_is_disabled"],
    "aws-open-ssh-rdp": [
        "ec2_securitygroup_allow_ingress_from_internet_to_tcp_port_22",
        "ec2_securitygroup_allow_ingress_from_internet_to_tcp_port_3389",
    ],
    "aws-public-s3": ["s3_bucket_level_public_access_block", "s3_bucket_public_access"],
    "aws-rds-public": ["rds_instance_no_public_access"],
    "aws-unencrypted-ebs": ["ec2_ebs_volume_encryption"],
    "aws-unencrypted-rds": ["rds_instance_storage_encrypted"],
    "aws-iam-user-no-mfa": ["iam_user_mfa_enabled_console_access"],
    "aws-iam-old-access-keys": ["iam_rotate_access_key_90_days"],
}


def fix_of(template: dict) -> str | None:
    """What enforce does to a match, as one word the portal explains; None: it only detects."""
    if not template["supports_enforce"]:
        return None
    action = template["build"]({})["enforce_actions"][0]
    return "disable" if action.get("disabled") else action["type"]


# A category maps to one of two dashboard sections: security vs finops.
def section_for(category: str) -> str:
    """Which dashboard section a category belongs to: 'security' or 'finops'."""
    return "security" if category == "security" else "finops"


def template_catalog(section: str | None = None) -> list[dict]:
    """Public catalog (no internal build callables) for the API/UI. Optionally
    filtered to a section ('security' or 'finops')."""
    out = []
    for key, t in BUILTIN_TEMPLATES.items():
        sect = section_for(t["category"])
        if section and sect != section:
            continue
        out.append(
            {
                "key": key,
                "name": t["name"],
                "description": t["description"],
                "category": t["category"],
                "section": sect,
                "provider": t["provider"],
                "resource": t["resource"],
                "min_capability": t["min_capability"],
                "supports_enforce": t["supports_enforce"],
                "param_schema": t["param_schema"],
                "fix": fix_of(t),
                "scan_checks": SCAN_CHECKS.get(key, []),
            }
        )
    return out


def get_template(key: str) -> dict | None:
    return BUILTIN_TEMPLATES.get(key)


def compile_policy(template_key: str, params: dict, mode: str, name: str) -> dict:
    """Compile a policy document. Destructive actions are included ONLY when
    mode == 'enforce' AND the template supports it; detect mode is pure read."""
    t = BUILTIN_TEMPLATES.get(template_key)
    if t is None:
        raise ValueError(f"unknown policy template: {template_key!r}")
    built = t["build"](params or {})
    policy = {
        "name": name,
        "resource": t["resource"],
        "filters": built.get("filters", []),
    }
    if mode == "enforce" and t.get("supports_enforce"):
        actions = built.get("enforce_actions", [])
        if actions:
            policy["actions"] = actions
    return {"policies": [policy]}
