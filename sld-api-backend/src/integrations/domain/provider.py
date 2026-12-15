# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

from typing import Literal

# Supported integration providers. "agent" is a generic API key bucket (e.g. an
# automation/agent token); github/gitlab grant private-repo git access; jira and
# monday are work-tracking integrations.
IntegrationProvider = Literal["github", "gitlab", "jira", "monday", "grafana", "c3x", "agent"]
