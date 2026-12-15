#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)
#
# Prints the Secret the chart needs, with a new random value for every key:
#   ./create-secret.sh cloudstack-secrets | kubectl -n cloudstack create -f -
# Use `create`, never `apply`: replacing SLD_SECRET_VAULT makes the stored cloud
# credentials unreadable. Back the Secret up.
set -euo pipefail
hex() { openssl rand -hex 32; }
cat <<YAML
apiVersion: v1
kind: Secret
metadata:
  name: ${1:-cloudstack-secrets}
stringData:
  SLD_SECRET_VAULT: "$(openssl rand -base64 32 | tr '+/' '-_')"
  SLD_SECRET_KEY: "$(hex)"
  SLD_REMOTE_STATE_TOKEN: "$(hex)"
  SLD_STATE_TOKEN_KEY: "$(hex)"
  SLD_MCP_DELEGATION_KEY: "$(hex)"
  SLD_PG_PASSWORD: "$(hex)"
  SLD_RABBIT_PASSWORD: "$(hex)"
YAML
