# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Flags of `terragrunt run` (v1.x), taken from `terragrunt run --help`.

SLD always passes --tf-path, --non-interactive and --no-color itself.
"""

SWITCHES = frozenset(
    {
        "all",
        "backend-bootstrap",
        "backend-require-bootstrap",
        "cas-offline",
        "cas-refresh",
        "dependency-fetch-output-from-state",
        "destroy-dependencies-check",
        "disable-bucket-update",
        "experiment-mode",
        "fail-fast",
        "filter-affected",
        "filter-allow-destroy",
        "graph",
        "inputs-debug",
        "log-disable",
        "log-show-abs-paths",
        "no-auto-approve",
        "no-auto-init",
        "no-auto-provider-cache-dir",
        "no-auto-retry",
        "no-cas",
        "no-dependency-fetch-output-from-state",
        "no-dependency-outputs",
        "no-discovery-auth-provider-cmd",
        "no-filters-file",
        "no-hooks",
        "no-stack-generate",
        "no-tips",
        "provider-cache",
        "queue-ignore-dag-order",
        "queue-ignore-errors",
        "source-update",
        "strict-mode",
        "summary-disable",
        "summary-per-unit",
        "tf-forward-stdout",
    }
)

VALUED = frozenset(
    {
        "auth-provider-cmd",
        "cas-clone-depth",
        "cas-probe-ttl",
        "config",
        "discovery-boundary",
        "download-dir",
        "experiment",
        "feature",
        "filter",
        "filters-file",
        "graph-root",
        "iam-assume-role",
        "iam-assume-role-duration",
        "iam-assume-role-session-name",
        "iam-assume-role-web-identity-token",
        "json-out-dir",
        "log-custom-format",
        "log-format",
        "log-level",
        "no-tip",
        "out-dir",
        "parallelism",
        "provider-cache-dir",
        "provider-cache-hostname",
        "provider-cache-port",
        "provider-cache-registry-names",
        "provider-cache-token",
        "report-file",
        "report-format",
        "report-schema-file",
        "source",
        "source-map",
        "strict-control",
        "version-manager-file-name",
        "working-dir",
    }
)
