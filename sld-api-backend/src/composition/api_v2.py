# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Assemble /api/v2: routers, the fail-closed guard and the error envelope."""

from collections.abc import Callable

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel
from sqlalchemy.orm import Session

from config.api import settings
from config.database import SessionLocal
from src.activity_logs.infrastructure.http import routes as activity_routes
from src.app_templates.infrastructure.http import routes as app_routes
from src.assistant.infrastructure.delegated_v2 import DelegatedReads
from src.assistant.infrastructure.http import assistant_v2, credential_routes, mcp_token_routes
from src.branding.infrastructure.http import routes as branding_routes
from src.branding.infrastructure.http.body_cap import LogoBodyCap
from src.budgets.infrastructure.http import routes as budget_routes
from src.cloud_accounts.application.ports import CheckQueue
from src.cloud_accounts.infrastructure.check_queue import CeleryCheckQueue
from src.cloud_accounts.infrastructure.http import issuer_routes
from src.cloud_accounts.infrastructure.http import routes as cloud_accounts
from src.cloud_accounts.infrastructure.issuer import RunIssuer, run_issuer
from src.cloud_inventory.infrastructure.http import routes as inventory_routes
from src.clusters.infrastructure.http import exec_routes as cluster_exec_routes
from src.clusters.infrastructure.http import routes as cluster_routes
from src.clusters.infrastructure.http import workload_routes as cluster_workload_routes
from src.composition import openapi
from src.cost_recommendations.infrastructure.http import routes as cost_recommendation_routes
from src.dashboards.infrastructure.http import routes_v2 as dashboard_routes
from src.dashboards.infrastructure.http import routes_v2_edits as dashboard_edits
from src.dashboards.infrastructure.http import routes_v2_regions as dashboard_regions
from src.deploy.infrastructure.http import actions as deployment_actions
from src.deploy.infrastructure.http import guards as deployment_guards
from src.deploy.infrastructure.http import imports as deployment_imports
from src.deploy.infrastructure.http import routes as deployment_routes
from src.deploy.infrastructure.http import state_routes as deployment_state
from src.deploy.infrastructure.remote_state import HttpRemoteState
from src.identity.infrastructure.authz.access import AccessDecider
from src.identity.infrastructure.http import (
    api_key_routes,
    avatar_routes,
    cli_login_routes,
    login_routes,
    member_routes,
    role_routes,
    sso_link_routes,
    sso_routes,
)
from src.identity.infrastructure.http.guard import FailClosedGuard, PublicSurface
from src.integrations.infrastructure.http import routes as integration_routes
from src.opa_policies.infrastructure.http import routes as opa_policy_routes
from src.opa_policies.infrastructure.opa_cli import cli_from_env
from src.opa_policies.infrastructure.opa_client import opa_from_env
from src.platform_admin.infrastructure.http import (
    password_routes,
    pending_routes,
    settings_routes,
    user_routes,
)
from src.platform_admin.infrastructure.http import (
    role_routes as platform_role_routes,
)
from src.policies.infrastructure.http import routes as governance_routes
from src.scans.infrastructure.http import routes as scan_routes
from src.scheduler.infrastructure.http import routes as schedule_routes
from src.shared_kernel.application.idempotency import IdempotencyStore
from src.shared_kernel.infrastructure.http import install_error_mapping
from src.shared_kernel.infrastructure.redis_idempotency import RedisIdempotency
from src.stacks.infrastructure.http import composition_routes as stack_compositions
from src.stacks.infrastructure.http import inference_routes as stack_inference
from src.stacks.infrastructure.http import repo_routes as stack_repos
from src.stacks.infrastructure.http import routes as stack_routes
from src.stacks.infrastructure.http import source_routes as stack_sources
from src.tasks.infrastructure.http import routes as task_routes
from src.tenancy.infrastructure.http import invitation_routes, project_routes
from src.tenancy.infrastructure.http import routes as tenancy
from src.webhooks.infrastructure.http import inbound_routes as webhook_inbound
from src.webhooks.infrastructure.http import routes as webhook_routes
from src.webhooks.infrastructure.http import trigger_routes as webhook_triggers
from src.workflows.infrastructure.http import routes as workflow_routes
from src.workflows.infrastructure.http import run_routes as workflow_run_routes

PREFIX = "/api/v2"

# Every v2 route is closed unless listed here, one by one, with the reason.
PUBLIC_ROUTES = {
    ("GET", "/health"): "liveness probe for compose and Kubernetes",
    ("GET", "/openapi.json"): "contract the web app, the CLI and MCP clients read",
    ("GET", "/docs"): "Swagger UI for people trying the API",
    ("GET", sso_routes.PROVIDERS_PATH): "the login page lists the providers before sign-in",
    ("POST", sso_routes.START_PATH): "SSO starts before the caller has any credential",
    ("POST", sso_routes.CALLBACK_PATH): "SSO ends by issuing the caller's first credential",
    **login_routes.PUBLIC,
    **cli_login_routes.PUBLIC,
    **mcp_token_routes.PUBLIC,
    **webhook_inbound.PUBLIC,
}
PUBLIC_V2 = PublicSurface.declare(PUBLIC_ROUTES)

health_router = APIRouter(tags=["Health"])


class HealthOut(BaseModel):
    status: str


@health_router.get("/health", operation_id="get_health", summary="Liveness probe")
def health() -> HealthOut:
    return HealthOut(status="ok")


# Each bounded context's v2 router, mounted in this order.
CONTEXT_ROUTES = (
    role_routes,
    member_routes,
    invitation_routes,
    api_key_routes,
    cli_login_routes,
    login_routes,
    sso_routes,
    sso_link_routes,
    avatar_routes,
    branding_routes,
    credential_routes,
    cost_recommendation_routes,
    mcp_token_routes,
    assistant_v2,
    opa_policy_routes,
    schedule_routes,
    deployment_routes,
    deployment_actions,
    deployment_state,
    task_routes,
    stack_routes,
    stack_sources,
    stack_repos,
    stack_inference,
    app_routes,
    stack_compositions,
    scan_routes,
    inventory_routes,
    activity_routes,
    budget_routes,
    integration_routes,
    webhook_routes,
    webhook_triggers,
    webhook_inbound,
    cluster_routes,
    cluster_workload_routes,
    cluster_exec_routes,
    deployment_guards,
    dashboard_routes,
    dashboard_edits,
    dashboard_regions,
    governance_routes,
    workflow_routes,
    workflow_run_routes,
    deployment_imports,
    password_routes,
    user_routes,
    pending_routes,
    platform_role_routes,
    settings_routes,
)


def build_v2(
    session_factory: Callable[[], Session] = SessionLocal,
    access: AccessDecider | None = None,
    sso: sso_routes.SsoWiring | None = None,
    checks: CheckQueue | None = None,
    issuer: RunIssuer | None = None,
    opa=None,
    opa_checker=None,
    idempotency: IdempotencyStore | None = None,
    remote_state=None,
) -> FastAPI:
    api = FastAPI(
        title=f"{settings.PROJECT_NAME} v2",
        version="2.0.0",
        openapi_tags=[{"name": n, "description": d} for n, d in openapi.TAGS.items()],
        **openapi.INFO,
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
    )
    api.state.session_factory = session_factory
    api.dependency_overrides.update(assistant_v2.OVERRIDES)
    api.state.access = access or AccessDecider()
    api.state.sso = sso or sso_routes.sso_from_env()
    api.state.checks = checks or CeleryCheckQueue()
    api.state.run_issuer = issuer or run_issuer()
    api.state.opa = opa if opa is not None else opa_from_env()
    api.state.opa_checker = opa_checker if opa_checker is not None else cli_from_env()
    api.state.idempotency = idempotency or RedisIdempotency()
    api.state.remote_state = remote_state or HttpRemoteState()
    public = PUBLIC_V2
    if api.state.run_issuer is not None:  # keyless on: its discovery is public, as OIDC needs
        api.include_router(issuer_routes.router)
        public = PublicSurface.declare(PUBLIC_ROUTES | issuer_routes.PUBLIC)
    api.include_router(health_router)
    api.include_router(tenancy.router)
    api.include_router(project_routes.router)
    api.include_router(cloud_accounts.router)
    for module in CONTEXT_ROUTES:
        api.include_router(module.router)
    install_error_mapping(api)
    openapi.describe(api, public)
    api.add_middleware(
        FailClosedGuard, public=public, session_factory=session_factory, delegated=DelegatedReads()
    )
    api.add_middleware(LogoBodyCap)  # outermost: an oversized upload is never parsed
    return api
