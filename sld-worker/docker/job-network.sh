#!/bin/sh
# The container runner's egress proxy.
#
# The runner gives every job its own internal network, with no IPv4 on the host's
# bridge, and attaches only this proxy to it (alias sld-egress): no host port, no
# SLD service and no other job is reachable. The proxy sits on OUTBOUND too and
# admits only the allowlisted hosts, resolving them itself and refusing private
# addresses unless an exact host:port rule (remote-state) names them.
# The worker needs SLD_RUNNER_EGRESS=sld-egress (the default).
#
#   RUNNER_IMAGE=<the job image> OUTBOUND=<a network that reaches the clouds and
#   remote-state> SLD_EGRESS_ALLOW=".amazonaws.com,registry.terraform.io,..." ./job-network.sh
set -eu
: "${RUNNER_IMAGE:?RUNNER_IMAGE is required}"
: "${OUTBOUND:?OUTBOUND is required (e.g. the compose network holding remote-state)}"
ALLOW="${SLD_EGRESS_ALLOW:-.amazonaws.com,.azure.com,.microsoftonline.com,.googleapis.com,registry.terraform.io,releases.hashicorp.com,registry.opentofu.org,github.com,.githubusercontent.com,galaxy.ansible.com,remote-state:8080}"

docker rm -f sld-egress >/dev/null 2>&1 || true
docker run -d --name sld-egress --restart unless-stopped --network "$OUTBOUND" \
    --read-only --cap-drop ALL --security-opt no-new-privileges --user 10000:10000 \
    -e SLD_EGRESS_ALLOW="$ALLOW" "$RUNNER_IMAGE" python -m src.worker.runners.egress_proxy
echo "egress proxy ready; allowlist: $ALLOW"
