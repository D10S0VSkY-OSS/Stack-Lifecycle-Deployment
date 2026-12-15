# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Lightweight, self-contained monthly cost estimator for a terraform plan.

This is a deterministic, offline estimator (no external pricing API/binary): it
reads `terraform show -json <plan>`, walks the planned resources and applies a
built-in price book of rough on-demand USD/month figures for the most common
billable resources. It is intentionally approximate — a directional "what will
this cost" signal shown next to the squad budget, not an invoice.

The pure functions here are unit-testable without terraform: feed
`estimate_from_plan_json(plan_dict)` a parsed plan and assert the breakdown.
"""

import json
import subprocess

# Rough on-demand USD/month (us-east-1, 730h). Unknown billable types fall back
# to DEFAULT_MONTHLY; types not listed are treated as free (count 0 in cost).
HOURS = 730

# Per-EC2-instance-type monthly cost (hourly * 730).
EC2_MONTHLY = {
    "t3.nano": 3.8,
    "t3.micro": 7.6,
    "t3.small": 15.2,
    "t3.medium": 30.4,
    "t3.large": 60.8,
    "t3.xlarge": 121.0,
    "t3.2xlarge": 243.0,
    "t2.micro": 8.5,
    "t2.small": 16.9,
    "t2.medium": 33.9,
    "m5.large": 70.1,
    "m5.xlarge": 140.0,
    "m5.2xlarge": 280.0,
    "c5.large": 62.0,
    "c5.xlarge": 124.0,
    "r5.large": 92.0,
    "r5.xlarge": 184.0,
}
EC2_DEFAULT = 30.0

# Flat monthly estimates for other common billable resource types.
FLAT_MONTHLY = {
    "aws_db_instance": 50.0,
    "aws_rds_cluster_instance": 60.0,
    "aws_eks_cluster": 73.0,
    "aws_nat_gateway": 32.0,
    "aws_lb": 16.0,
    "aws_alb": 16.0,
    "aws_elb": 18.0,
    "aws_elasticache_cluster": 15.0,
    "aws_elasticache_replication_group": 30.0,
    "aws_eip": 3.6,
    "aws_ebs_volume": 8.0,
    "aws_efs_file_system": 6.0,
    "aws_cloudfront_distribution": 10.0,
    "aws_redshift_cluster": 180.0,
    "google_compute_instance": 35.0,
    "google_sql_database_instance": 50.0,
    "google_container_cluster": 73.0,
    "azurerm_virtual_machine": 70.0,
    "azurerm_linux_virtual_machine": 70.0,
    "azurerm_windows_virtual_machine": 90.0,
    "azurerm_kubernetes_cluster": 73.0,
    "azurerm_mssql_database": 50.0,
}
DEFAULT_MONTHLY = 0.0  # non-listed types assumed free (vpc, subnet, iam, sg, ...)

# Billed per request, GB or invocation: no fixed monthly figure, so the card says
# "depends on usage" rather than a bare zero.
USAGE_PRICED = frozenset({
    "aws_s3_bucket", "aws_sqs_queue", "aws_sns_topic", "aws_lambda_function",
    "aws_dynamodb_table", "aws_cloudwatch_log_group", "aws_api_gateway_rest_api",
    "aws_apigatewayv2_api", "google_storage_bucket", "google_pubsub_topic",
    "google_cloudfunctions_function", "google_cloudfunctions2_function",
    "google_cloud_run_v2_service", "azurerm_storage_account", "azurerm_function_app",
    "azurerm_linux_function_app", "azurerm_servicebus_namespace",
})  # fmt: skip


def _usage_priced(module: dict) -> int:
    own = sum(res.get("type") in USAGE_PRICED for res in (module or {}).get("resources") or [])
    return own + sum(_usage_priced(child) for child in (module or {}).get("child_modules") or [])


def _resource_monthly(rtype: str, values: dict) -> float:
    if rtype == "aws_instance":
        itype = (values or {}).get("instance_type") or ""
        return EC2_MONTHLY.get(itype, EC2_DEFAULT)
    if rtype == "aws_autoscaling_group":
        # Approximate ASG cost by desired_capacity * a default instance.
        cap = (values or {}).get("desired_capacity") or 1
        try:
            return float(cap) * EC2_DEFAULT
        except TypeError, ValueError:
            return EC2_DEFAULT
    return FLAT_MONTHLY.get(rtype, DEFAULT_MONTHLY)


def _walk_module(module: dict, acc: dict) -> None:
    """Accumulate {resource_type: total_monthly} over a module tree."""
    for res in (module or {}).get("resources", []) or []:
        rtype = res.get("type", "")
        monthly = _resource_monthly(rtype, res.get("values"))
        if monthly:
            acc[rtype] = acc.get(rtype, 0.0) + monthly
    for child in (module or {}).get("child_modules", []) or []:
        _walk_module(child, acc)


def estimate_from_plan_json(plan: dict, currency: str = "USD") -> dict:
    """Estimate monthly cost from a parsed `terraform show -json` plan.

    Returns {"monthly": float, "currency": str, "breakdown": [{type, monthly}],
    "note": str}. Always returns a dict (never raises on shape issues)."""
    acc: dict = {}
    usage_priced = 0
    try:
        root = (plan or {}).get("planned_values", {}).get("root_module", {})
        _walk_module(root, acc)
        usage_priced = _usage_priced(root)
    except Exception:
        pass
    breakdown = [
        {"type": t, "monthly": round(m, 2)} for t, m in sorted(acc.items(), key=lambda kv: -kv[1])
    ]
    total = round(sum(acc.values()), 2)
    return {
        "monthly": total,
        "currency": currency,
        "breakdown": breakdown,
        "usage_priced": usage_priced,
        "note": "Approximate on-demand estimate from the plan (built-in price book).",
    }


def plan_json_of(iac_bin: str, plan_file: str, cwd: str | None = None) -> dict | None:
    """`<iac_bin> show -json <plan_file>`, or None when it cannot be read (the gate
    then treats the engine as one without plan JSON)."""
    try:
        proc = subprocess.run(
            [iac_bin, "show", "-json", plan_file],
            capture_output=True, text=True, timeout=120, cwd=cwd,
        )  # fmt: skip
        return json.loads(proc.stdout) if proc.returncode == 0 and proc.stdout.strip() else None
    except OSError, subprocess.SubprocessError, ValueError:
        return None


def estimate_from_plan_file(
    iac_bin: str, plan_file: str, currency: str = "USD", cwd: str | None = None
) -> dict | None:
    """Run `<iac_bin> show -json <plan_file>` and estimate. Best-effort: returns
    None on any failure so a costing hiccup never affects the deploy. `cwd` is the
    deploy dir (the plan_file is relative to it) now that we no longer os.chdir."""
    try:
        proc = subprocess.run(
            [iac_bin, "show", "-json", plan_file],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=cwd,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        return estimate_from_plan_json(json.loads(proc.stdout), currency)
    except Exception:
        return None


def destroy_count_from_plan_file(
    iac_bin: str, plan_file: str, cwd: str | None = None
) -> int | None:
    """How many resources the plan would DELETE (incl. replacements). Best-effort:
    runs `<iac_bin> show -json <plan_file>` and counts resource_changes whose
    actions include "delete". Returns None on any failure."""
    try:
        proc = subprocess.run(
            [iac_bin, "show", "-json", plan_file],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=cwd,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        data = json.loads(proc.stdout)
        count = 0
        for rc in data.get("resource_changes", []) or []:
            actions = (rc.get("change") or {}).get("actions") or []
            if "delete" in actions:
                count += 1
        return count
    except Exception:
        return None
