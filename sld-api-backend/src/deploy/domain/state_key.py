# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Remote state key of a deployment, stored in deployments.state_key.

Migrated rows keep the worker's old `{stack}-{squad}-{env}-{name}` so their state
stays reachable. New deployments get a key namespaced by workspace with a random
part: no name a tenant picks can reach another deployment's state, and no dash
in a name can make two keys equal. No `/`: the route is /terraform_state/{key}.
"""

import uuid


def new_state_key(workspace_id: uuid.UUID) -> str:
    return f"ws-{workspace_id.hex}--{uuid.uuid4().hex}"
