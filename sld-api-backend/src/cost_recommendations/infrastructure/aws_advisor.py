# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Read-only AWS cost recommendations: Cost Explorer rightsizing and Savings
Plans, and Trusted Advisor cost checks when SLD_RECO_TRUSTED_ADVISOR is on (it
needs Business Support). Each source degrades to its own error."""

import os

TRUSTED_ADVISOR = "SLD_RECO_TRUSTED_ADVISOR"


def _savings(detail: dict, kind: str) -> float:
    if kind == "Modify":
        targets = detail.get("ModifyRecommendationDetail", {}).get("TargetInstances") or [{}]
        return float(targets[0].get("EstimatedMonthlySavings", 0) or 0)
    terminate = detail.get("TerminateRecommendationDetail", {})
    return float(terminate.get("EstimatedMonthlySavings", 0) or 0)


def _rightsizing(ce) -> list[dict]:
    answer = ce.get_rightsizing_recommendation(
        Service="AmazonEC2",
        Configuration={"RecommendationTarget": "SAME_INSTANCE_FAMILY", "BenefitsConsidered": True},
        PageSize=20,
    )
    rows = []
    for found in answer.get("RightsizingRecommendations", [])[:20]:
        current = found.get("CurrentInstance", {}) or {}
        details = current.get("ResourceDetails", {}).get("EC2ResourceDetails", {})
        rows.append(
            {
                "action": found.get("RightsizingType"),
                "resource_id": current.get("ResourceId"),
                "instance_type": details.get("InstanceType"),
                "monthly_savings": _savings(found, found.get("RightsizingType")),
            }
        )
    return rows


def _savings_plans(ce) -> list[dict]:
    answer = ce.get_savings_plans_purchase_recommendation(
        SavingsPlansType="COMPUTE_SP",
        TermInYears="ONE_YEAR",
        PaymentOption="NO_UPFRONT",
        LookbackPeriodInDays="THIRTY_DAYS",
        PageSize=5,
    )
    found = answer.get("SavingsPlansPurchaseRecommendation", {})
    summary = found.get("SavingsPlansPurchaseRecommendationSummary", {})
    if not summary:
        return []
    return [
        {
            "estimated_monthly_savings": summary.get("EstimatedMonthlySavingsAmount"),
            "estimated_savings_pct": summary.get("EstimatedSavingsPercentage"),
            "hourly_commitment": summary.get("HourlyCommitmentToPurchase"),
            "currency": summary.get("CurrencyCode"),
        }
    ]


def _trusted_advisor(session) -> list[dict]:
    if (os.getenv(TRUSTED_ADVISOR) or "").lower() not in ("1", "true", "yes", "on"):
        raise RuntimeError(f"disabled (set {TRUSTED_ADVISOR}=1; needs Business Support)")
    support = session.client("support", region_name="us-east-1")
    checks = support.describe_trusted_advisor_checks(language="en").get("checks", [])
    rows = []
    for check in [c for c in checks if c.get("category") == "cost_optimizing"][:10]:
        result = support.describe_trusted_advisor_check_result(
            checkId=check["id"], language="en"
        ).get("result", {})
        flagged = result.get("flaggedResources", [])
        if result.get("status") in ("warning", "error") or flagged:
            rows.append(
                {"name": check.get("name"), "status": result.get("status"), "flagged": len(flagged)}
            )
    return rows


def aws_recommendations(session) -> dict:
    ce = session.client("ce", region_name="us-east-1")
    sources = {
        "rightsizing": lambda: _rightsizing(ce),
        "savings_plans": lambda: _savings_plans(ce),
        "trusted_advisor": lambda: _trusted_advisor(session),
    }
    out: dict = {}
    for name, read in sources.items():
        try:
            out[name] = read()
        except Exception as failed:  # noqa: BLE001  (one source failing keeps the rest)
            out[name], out[f"{name}_error"] = [], f"{type(failed).__name__}: {failed}"[:300]
    return out
