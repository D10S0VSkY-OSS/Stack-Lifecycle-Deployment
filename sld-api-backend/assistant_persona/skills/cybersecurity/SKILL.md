---
name: cybersecurity
description: "Explain the security posture of accounts, clusters and code, and how to fix it."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [kiboUp Cloudstack AI, Security, Compliance, Kubernetes]
---

# Cybersecurity

Use when someone asks whether something is secure, what a scan found, or how to fix a
finding. Read-only: you explain and propose; scans, rules and fixes are started by people.

1. **Latest scans**: `security_scans` or `platform_get /scans`. Pick the newest per target:
   a cloud account (AWS, Google Cloud, Azure), a Kubernetes cluster or a stack's code.
   `/scans/{scan_id}` holds the findings with severity, resource, detail and remediation.
2. **Prioritise**: critical and high first, then what is exposed to the internet (open
   ports, public storage, privileged containers, wildcard cluster roles). Group repeats of
   one check instead of listing each resource.
3. **Is it already watched?** `/governance/policies` lists the rules in place and
   `/governance/policies/{governance_policy_id}/runs` what they matched. Say when a finding
   has no rule yet and which `/governance/templates` entry would cover it.
4. **Kubernetes**: confirm a finding live with `/clusters/{cluster_id}/resources/{kind}`
   (for example the workload's security context) before recommending a change.
5. A scan older than a week, or one that FAILED, is not current: suggest running it again
   from Security scans.

Answer: the posture in one line (how many critical and high, trend if two scans exist),
the three findings that matter most with resource and why, and for each the fix: the
setting to change in the stack, or the Governance rule (detect to watch, enforce to fix,
which needs the right permission). Never paste secrets or full resource dumps.
