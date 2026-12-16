# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What the /api/v2 document says beyond its routes: who publishes it, what each tag groups,
how callers sign in, and the errors the app answers for every route.

Authentication runs in a middleware (FailClosedGuard) and the error envelope in exception
handlers, so FastAPI cannot see either: they are written into the document here."""

from fastapi import FastAPI

from src.identity.infrastructure.http.guard import PublicSurface

DESCRIPTION = """REST API for the web app, the assistant (MCP), the CLI and scripts.

* **Sign-in**: send `Authorization: Bearer <token>`, with a personal API key (`sld_...`) or the
  access token of `POST /auth/token`.
* **Workspaces**: every resource lives under `/workspaces/{ws}`, the workspace's id or slug.
* **Errors**: every 4xx and 5xx answer is an `ErrorOut`; branch on `error.code`, not the message.
* **Pages**: lists that return `items` and `next_cursor` are paged; pass `next_cursor` back as
  `cursor`, until it is null.
* **Runs**: a 202 means the work is queued; follow it through the task it names.
"""
INFO = {
    "description": DESCRIPTION,
    "contact": {
        "name": "Stack Lifecycle Deployment",
        "url": "https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment",
    },
    "license_info": {"name": "Apache License 2.0", "identifier": "Apache-2.0"},
}

TAGS = {
    "Sign-in": "Password and SSO sign-in, and the first user of a new install.",
    "CLI sign-in": "Device-style sign-in of the CLI, approved from the browser.",
    "Me": "The signed-in user: profile, language, photo, password and linked SSO accounts.",
    "Workspaces": "The tenants: each one isolates its projects, accounts and deployments.",
    "Projects": "Group deployments inside a workspace; roles are granted per project.",
    "Environments": "Where a project deploys to: dev, staging, production...",
    "Members": "Who belongs to a workspace, and the roles they hold in it.",
    "Invitations": "Bring someone into a workspace by email.",
    "Roles": "Named sets of permissions, built-in or defined by the workspace.",
    "API keys": "Personal credentials for scripts and the CLI.",
    "MCP tokens": "Personal credentials for external MCP clients.",
    "Cloud accounts": "Credentials for the clouds, clusters and hosts that deployments use.",
    "Cloud inventory": "Live resources of a cloud account, to fill a form with.",
    "Clusters": "Kubernetes clusters: read workloads and operate them.",
    "Stacks": "Infrastructure code in git, and the variables it asks for.",
    "Deployments": "A stack applied to an environment: plan, apply, destroy, drift and state.",
    "Tasks": "Queued and finished runs, with their logs.",
    "Workflows": "Deployments chained in steps, with approvals, and their runs.",
    "Webhooks": "Events sent to other systems, and addresses they call to run an action.",
    "Schedules": "Runs on a cron: plans, drift checks, scans, power on and off.",
    "Scans": "Security scans of cloud accounts and stacks.",
    "OPA policies": "Rego rules that a plan must pass before it is applied.",
    "Governance": "Policies over the resources already running.",
    "Budgets": "Spending limits and how much of them is used.",
    "Cost recommendations": "Savings the cloud providers suggest.",
    "Dashboards": "Charts over a workspace's deployments, costs and scans.",
    "Activity": "Who did what: the audit log of a workspace.",
    "Integrations": "Tokens for git hosts and other tools.",
    "Assistant": "The AI assistant: conversations, runs and notices.",
    "Assistant credential": "The credential the assistant uses to call the platform.",
    "Branding": "A workspace's name, colours and logo.",
    "Platform": "Administration of the whole install: users, roles and settings.",
    "Health": "Is the API up.",
}

BEARER = "ApiKeyOrBearer"
SECURITY_SCHEME = {
    "type": "http",
    "scheme": "bearer",
    "description": "A personal API key (sld_...) or an access token.",
}
REASONS = {
    "400": "The request cannot be served as sent",
    "401": "No valid credential",
    "403": "The caller lacks the permission",
    "404": "Not found, or not visible to the caller",
    "409": "Conflicts with the current state",
    "413": "The body is too large",
    "422": "The request is not valid; `error.fields` names each wrong field",
    "429": "Too many attempts; retry later",
    "502": "An external service failed",
    "503": "A dependency is down; try again",
}
LOCATION = {
    "Location": {"description": "URL of the new resource or run", "schema": {"type": "string"}}
}
# Operations that answer 201 or 202 with a Location header.
LOCATED = frozenset(
    """
    create_workspace create_project create_environment create_cloud_account create_role
    create_binding create_invitation create_api_key rotate_api_key create_schedule
    create_deployment create_stack create_budget create_integration create_dashboard
    create_governance_policy create_workflow run_workflow create_platform_user
    create_platform_role plan_deployment apply_deployment destroy_deployment
    check_deployment_drift power_off_deployment power_on_deployment import_deployment
    """.split()
)
# Parameters of the assistant's routes, declared without a description.
ASSISTANT_PARAMETERS = {
    "conversation_id": "conversation id",
    "cursor": "next_cursor of the previous page",
    "kind": "only notices of this kind",
    "limit": "page size",
    "notice_id": "notice id",
    "run_id": "assistant run id",
    "severity": "only notices of this severity",
    "state": "only notices the reader left in this state",
    "status": "only notices with this status",
}
METHODS = frozenset({"get", "post", "put", "patch", "delete"})


def _error(status: str) -> dict:
    schema = {"$ref": "#/components/schemas/ErrorOut"}
    return {"description": REASONS[status], "content": {"application/json": {"schema": schema}}}


def _finish(document: dict, public: PublicSurface) -> None:
    schemas = document["components"]["schemas"]
    for unused in ("HTTPValidationError", "ValidationError"):  # never sent: see _invalid_request
        schemas.pop(unused, None)
    document["components"]["securitySchemes"] = {BEARER: SECURITY_SCHEME}
    for path, item in document["paths"].items():
        for method in METHODS & item.keys():
            _finish_operation(item[method], private=not public.allows(method, path))


def _finish_operation(operation: dict, private: bool) -> None:
    responses = operation["responses"]
    operation.pop("security", None)
    if private:
        operation["security"] = [{BEARER: []}]
    always = {"401", "503"} if private else set()
    for status in always | (responses.keys() & REASONS.keys()):
        responses[status] = _error(status)
    if operation["operationId"] in LOCATED:
        for status in responses.keys() & {"201", "202"}:
            responses[status]["headers"] = LOCATION
    for parameter in operation.get("parameters", ()):
        if "Assistant" in operation["tags"] and parameter["name"] in ASSISTANT_PARAMETERS:
            parameter.setdefault("description", ASSISTANT_PARAMETERS[parameter["name"]])


def describe(api: FastAPI, public: PublicSurface) -> None:
    """Complete the generated document, once, when it is first asked for."""
    generate = api.openapi

    def openapi() -> dict:
        if api.openapi_schema is None:
            _finish(generate(), public)
        return api.openapi_schema

    api.openapi = openapi
