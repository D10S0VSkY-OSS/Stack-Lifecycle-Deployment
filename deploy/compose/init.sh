#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)
#
# Writes .env with a new random value for every secret. Usage: ./init.sh [light|pro]
# Never overwrites an existing .env: without its vault key the stored cloud
# credentials cannot be read again. Back it up.
set -euo pipefail
cd "$(dirname "$0")"
edition=${1:-light}
case $edition in
  light) files=compose.yaml ;;
  pro) files=compose.yaml:compose.pro.yaml ;;
  *) echo "usage: $0 [light|pro]" >&2; exit 2 ;;
esac
if [[ -e .env ]]; then
  echo ".env already exists and was left as it is." >&2
  echo "To change edition, set COMPOSE_FILE=$files in it." >&2
  exit 1
fi
hex() { openssl rand -hex 32; }
umask 077
cat >.env <<ENV
COMPOSE_FILE=$files
# Address people open in the browser. With https the session cookie is Secure.
SLD_PUBLIC_URL=http://localhost:3110
SLD_WEB_BIND=127.0.0.1:3110

# Keep SLD_SECRET_VAULT for ever: it encrypts the stored credentials.
SLD_SECRET_VAULT=$(openssl rand -base64 32 | tr '+/' '-_')
SLD_SECRET_KEY=$(hex)
SLD_REMOTE_STATE_TOKEN=$(hex)
SLD_STATE_TOKEN_KEY=$(hex)
SLD_MCP_DELEGATION_KEY=$(hex)
SLD_PG_PASSWORD=$(hex)
SLD_RABBIT_PASSWORD=$(hex)
ENV
echo "Wrote $PWD/.env ($edition edition). Start with: docker compose up -d"
