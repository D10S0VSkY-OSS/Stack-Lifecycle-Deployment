# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Who is asking, in which workspace, and what they may read.

A call carries two credentials and needs both (decision 3, intersection):

- `Authorization: Bearer sldak_<key id>.<secret>`: the workspace's assistant
  credential (table `assistant_credentials`, secret stored hashed). It names the
  workspace and caps every call to reading it.
- `X-SLD-User: <delegation>`: an API-signed, short-lived token for the asking
  user in that workspace, with the projects their bindings let them read whole
  (`p`) and the single environments they reach (`e`, "project/environment", `*`
  for every project), both `deployments:read` as decided by the API's Casbin.

The effective scope is the workspace of both (they must match) and the user's
projects inside it. Rows with an environment (deployments, scans) also open to
the user's environments, tasks follow their deployment, and rows with a project
only stay closed to environment bindings. The workspace credential alone, or a
user token alone, reads nothing. Every query filters `workspace_id = :ws` and
runs with the RLS setting.
"""

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

from sqlalchemy import text

CREDENTIAL_PREFIX = "sldak_"
DELEGATION_PREFIX = "slddu"
EVERY_PROJECT = "*"


# (project or None = every project, environment): one environment a binding reaches.
Place = tuple[str | None, str]


@dataclass(frozen=True)
class Caller:
    workspace_id: str
    user_id: int
    projects: frozenset[str] | None  # None: every project of the workspace
    environments: frozenset[Place] = frozenset()  # beyond the whole projects


def _environments(claims: dict) -> frozenset[Place]:
    """`e` of a delegation; a token without it reaches whole projects only."""
    found = (str(raw).partition("/") for raw in claims.get("e") or [])
    return frozenset(
        (None if project == EVERY_PROJECT else project, environment)
        for project, _, environment in found
        if project and environment
    )


def _b64decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def read_delegation(key: bytes, token: str, now: float | None = None) -> dict | None:
    """Claims {u, w, p, exp} of a valid, unexpired delegation; None otherwise."""
    parts = (token or "").split(".")
    if not key or len(parts) != 3 or parts[0] != DELEGATION_PREFIX:
        return None
    expected = hmac.new(key, parts[1].encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64decode(parts[2]), expected):
        return None
    claims = json.loads(_b64decode(parts[1]))
    return claims if claims.get("exp", 0) > (now or time.time()) else None


def credential_workspace(conn, token: str) -> str | None:
    """The workspace an assistant credential belongs to; None when unknown."""
    if not token.startswith(CREDENTIAL_PREFIX) or "." not in token:
        return None
    key_id, secret = token[len(CREDENTIAL_PREFIX) :].split(".", 1)
    row = conn.execute(
        text("SELECT workspace_id, secret_hash FROM assistant_credentials WHERE key_id = :k"),
        {"k": key_id},
    ).first()
    digest = hashlib.sha256(secret.encode()).hexdigest()
    if row is None or not hmac.compare_digest(row[1], digest):
        return None
    return str(row[0])


def caller_of(workspace_id: str | None, claims: dict | None) -> Caller | None:
    """The intersection: both credentials, the same workspace, the user's projects."""
    if not workspace_id or not claims or str(claims.get("w")) != workspace_id:
        return None
    projects = claims.get("p") or []
    if EVERY_PROJECT in projects:
        return Caller(workspace_id, int(claims["u"]), None)
    whole = frozenset(str(p) for p in projects)
    return Caller(workspace_id, int(claims["u"]), whole, _environments(claims))


def _mark(key: str, postgres: bool) -> str:
    return f"CAST(:{key} AS uuid)" if postgres else f":{key}"


def _whole_projects(caller: Caller, alias: str, postgres: bool) -> tuple[list[str], dict]:
    keys = [f"pj{i}" for i in range(len(caller.projects or ()))]
    if not keys:
        return [], {}
    marks = ",".join(_mark(k, postgres) for k in keys)
    params = dict(zip(keys, sorted(caller.projects), strict=True))
    return [f"{alias}project_id IN ({marks})"], params


def _environment_terms(caller: Caller, alias: str, postgres: bool) -> tuple[list[str], dict]:
    terms, params = [], {}
    for i, (project, environment) in enumerate(sorted(caller.environments, key=str)):
        parts = [f"{alias}environment_id = {_mark(f'ev{i}', postgres)}"]
        params[f"ev{i}"] = environment
        if project is not None:
            parts.append(f"{alias}project_id = {_mark(f'ep{i}', postgres)}")
            params[f"ep{i}"] = project
        terms.append("(" + " AND ".join(parts) + ")")
    return terms, params


def _any_of(clause: str, terms: list[str], params: dict) -> tuple[str, dict]:
    """The workspace clause and at least one term; no term, no row."""
    if not terms:
        return f"{clause} AND 1 = 0", params
    return f"{clause} AND ({' OR '.join(terms)})", params


def tenant_clause(caller: Caller, alias: str = "", postgres: bool = True) -> tuple[str, dict]:
    """Rows with a project only: `workspace_id = :ws`, plus the whole projects reached."""
    clause, params = f"{alias}workspace_id = :ws", {"ws": caller.workspace_id}
    if caller.projects is None:
        return clause, params
    terms, more = _whole_projects(caller, alias, postgres)
    return (f"{clause} AND {terms[0]}", params | more) if terms else _any_of(clause, [], params)


def place_clause(caller: Caller, alias: str = "", postgres: bool = True) -> tuple[str, dict]:
    """Rows with a project and an environment: whole projects or environments reached."""
    clause, params = f"{alias}workspace_id = :ws", {"ws": caller.workspace_id}
    if caller.projects is None:
        return clause, params
    whole, more = _whole_projects(caller, alias, postgres)
    placed, most = _environment_terms(caller, alias, postgres)
    return _any_of(clause, whole + placed, params | more | most)


def task_clause(caller: Caller, alias: str = "", postgres: bool = True) -> tuple[str, dict]:
    """Tasks have no environment: whole projects, or a deployment in a reached environment."""
    clause, params = f"{alias}workspace_id = :ws", {"ws": caller.workspace_id}
    if caller.projects is None:
        return clause, params
    whole, more = _whole_projects(caller, alias, postgres)
    placed, most = _environment_terms(caller, "d.", postgres)
    deployed = (
        [f"{alias}deploy_id IN (SELECT d.id FROM deployments d WHERE d.workspace_id = :ws"
         f" AND ({' OR '.join(placed)}))"]
        if placed
        else []
    )  # fmt: skip
    return _any_of(clause, whole + deployed, params | more | most)


def stack_visible(caller: Caller, project_ids) -> bool:
    """stacks.project_ids: [] = every project (v1 squad "*"); else any shared project."""
    if caller.projects is None:
        return True
    ids = project_ids if isinstance(project_ids, list) else json.loads(project_ids or "[]")
    return bool(caller.projects) and (not ids or bool(caller.projects & {str(i) for i in ids}))


def scoped_rows(engine, caller: Caller, sql: str, params: dict, limit: int) -> list[dict]:
    """One transaction with the RLS setting: the database checks the tenant too."""
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(
                text("SELECT set_config('sld.workspace_id', :ws, true)"),
                {"ws": caller.workspace_id},
            )
        return [dict(r) for r in conn.execute(text(sql), params).mappings().all()[:limit]]
