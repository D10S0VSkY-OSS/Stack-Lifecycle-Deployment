# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Cross-tenant suite, parametrised from the OpenAPI.

Two workspaces A and B. Every v2 operation with a path parameter is called by A's
callers with B's ids: the answer is 404 and nothing in B changes. Operations on a
resource inside a workspace are also called on A's workspace with B's resource ids,
which only the repository scoping can stop. A new route with a path parameter fails
test_every_parametrised_route_is_covered until it is added here.
"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select, text

from src.assistant.infrastructure import mcp_tokens
from src.branding.infrastructure.models import WorkspaceBrandingRow
from src.cloud_accounts.infrastructure.models import CloudAccountBindingRow, CloudAccountRow
from src.composition.api_v2 import PREFIX
from src.identity.infrastructure.models import RoleBindingRow, WorkspaceRoleRow
from src.identity.infrastructure.sso_models import UserAvatarRow
from src.shared.security.vault import encrypt
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.infrastructure.tenant import TENANT_TABLES
from src.stacks.infrastructure.models import Stack
from src.tenancy.domain.invitation import token_hash
from src.tenancy.infrastructure.invitation_models import InvitationRow
from src.tenancy.infrastructure.models import (
    EnvironmentRow,
    ProjectRow,
    WorkspaceMemberRow,
    WorkspaceRow,
)
from src.tenancy.infrastructure.v1_scope import SCOPE, bind_workspace
from src.users.infrastructure import repositories as users
from src.users.infrastructure.models import ApiKey

# operation_id -> JSON body sent with B's ids (None: no body).
COMPOSITION = {
    "name": "planted",
    "cloud": "custom",
    "modules": [{"id": "x", "source": "a/b/c"}],
}
COVERED = {
    "get_workspace": None,
    "update_workspace": {"name": "taken over"},
    "update_workspace_settings": {"project_term": {"key": "squad"}},
    "update_my_workspace_preferences": {"cloud_view": "per_provider"},
    "get_my_workspace_permissions": None,
    "list_projects": None,
    "create_project": {"name": "planted"},
    "get_project": None,
    "update_project": {"name": "taken over"},
    "delete_project": None,
    "list_environments": None,
    "create_environment": {"name": "planted"},
    "get_environment": None,
    "update_environment": {"name": "taken over"},
    "delete_environment": None,
    "list_permissions": None,
    "list_roles": None,
    "create_role": {"key": "planted", "name": "planted"},
    "get_role": None,
    "update_role": {"name": "taken over"},
    "delete_role": None,
    "list_members": None,
    "get_member": None,
    "get_member_avatar": None,
    "update_member": {"is_owner": True},
    "delete_member": None,
    "create_binding": lambda refs: {"role": refs["role"]},
    "delete_binding": None,
    "list_invitations": None,
    "create_invitation": lambda refs: {"email": "planted@example.com", "role": refs["role"]},
    "delete_invitation": None,
    "preview_invitation": None,
    "accept_invitation": None,
    "list_api_keys": None,
    "create_api_key": {"name": "planted"},
    "get_api_key": None,
    "rotate_api_key": None,
    "delete_api_key": None,
    "list_cloud_providers": None,
    "list_cloud_accounts": None,
    "create_cloud_account": lambda refs: _planted_account(refs),
    "get_cloud_account": None,
    "update_cloud_account": {"name": "taken over", "credentials": {"PLANTED": "1"}},
    "delete_cloud_account": None,
    "put_cloud_account_bindings": lambda refs: {"bindings": [{"project": refs["project"]}]},
    "check_cloud_account": None,
    "get_assistant_credential": None,
    "rotate_assistant_credential": None,
    "get_branding": None,
    "update_branding": {"preset": "kiboup", "platform_name": "taken over"},
    "upload_branding_logo": None,
    "delete_branding_logo": None,
    "get_branding_logo": None,
    "list_cost_recommendations": None,
    "list_mcp_tokens": None,
    "create_mcp_token": {"name": "planted"},
    "revoke_mcp_token": None,
    "list_opa_policies": None,
    "get_opa_policy": None,
    "create_opa_policy": {"name": "planted", "rego": "deny contains 1 if false"},
    "update_opa_policy": {"name": "planted", "rego": "deny contains 1 if false"},
    "delete_opa_policy": None,
    "evaluate_opa_policy": {"rego": "deny contains 1 if false", "input": {}},
    "list_opa_policy_examples": None,
    "list_webhooks": None,
    "create_webhook": {
        "name": "p",
        "destination": {"kind": "webhook", "url": "https://1.1.1.1/x"},
        "topics": ["drift.detected"],
    },
    "switch_webhook": {"enabled": False},
    "delete_webhook": None,
    "list_webhook_deliveries": None,
    "test_webhook": None,
    "redeliver_webhook": None,
    "list_webhook_triggers": None,
    "create_webhook_trigger": lambda refs: {
        "name": "planted",
        "target_kind": "deployment",
        "target_id": int(refs["deployment_id"]),
        "action": "plan",
    },
    "switch_webhook_trigger": {"enabled": False},
    "delete_webhook_trigger": None,
    "list_webhook_calls": None,
    "list_schedules": None,
    "create_schedule": lambda refs: {
        "action": "custodian",
        "cron": "0 3 * * *",
        "policy_id": int(refs["gov_policy"]),
    },
    "get_schedule": None,
    "update_schedule": {"cron": "0 4 * * *"},
    "delete_schedule": None,
    "list_schedule_runs": None,
    "run_schedule": None,
    "list_deployments": None,
    "create_deployment": lambda refs: {
        "name": "planted",
        "stack": "b-stack",
        "project": refs["project"],
        "environment": refs["environment"],
    },
    "get_deployment": None,
    "update_deployment": {"tags": ["planted"]},
    "delete_deployment": None,
    "get_deployment_variables": None,
    "plan_deployment": None,
    "apply_deployment": None,
    "destroy_deployment": None,
    "check_deployment_drift": None,
    "power_off_deployment": None,
    "power_on_deployment": None,
    "get_deployment_power_plan": None,
    "approve_deployment": {"approve": True},
    "get_deployment_outputs": None,
    "get_deployment_state": None,
    "lock_deployment_state": None,
    "unlock_deployment_state": None,
    "list_scope_outputs": None,
    "drop_task_result": None,
    "get_stack_variables": None,
    "discover_git_repos": None,
    "discover_git_stacks": None,
    "list_stack_branches": None,
    "list_stack_tfvars": None,
    "list_stack_versions": None,
    "get_stack_readme": None,
    "list_source_refs": None,
    "list_source_stacks": None,
    "list_engine_versions": None,
    "list_module_catalog": None,
    "describe_module": None,
    "list_repository_modules": None,
    "preview_composition": COMPOSITION,
    "save_composition": lambda refs: {"spec": COMPOSITION, "project": refs["project"]},
    "get_stack_monorepo": None,
    "put_stack_monorepo": {"git_repo": "https://example.com/r.git"},
    "list_scans": None,
    "get_scan": None,
    "delete_scan": None,
    "scan_stack": {},
    "scan_cloud_account": {"provider": "aws", "binding_id": 77},
    "list_cloud_resources": None,
    "list_inventory_resources": None,
    "list_tasks": None,
    "get_task": None,
    "stream_task_logs": None,
    "list_stacks": None,
    "create_stack": lambda refs: {
        "name": "aws_planted",
        "git_repo": "https://example.com/r.git",
        "projects": [refs["project"]],
    },
    "create_app": lambda refs: {
        "template": "fastapi",
        "name": "planted",
        "projects": [refs["project"]],
    },
    "get_stack": None,
    "update_stack": {"description": "taken over"},
    "delete_stack": None,
    "get_stack_form": None,
    "put_stack_form": {"sections": [], "fields": {}},
    "preview_stack_variables": {"git_repo": "https://example.com/r.git"},
    "list_activity": None,
    "list_budgets": None,
    "create_budget": lambda refs: {"project": refs["project"], "amount": 1},
    "get_budget": None,
    "update_budget": {"amount": 99},
    "delete_budget": None,
    "get_finops_summary": None,
    "list_integrations": None,
    "create_integration": lambda refs: {
        "name": "planted",
        "provider": "github",
        "token": "t",
        "projects": [refs["project"]],
    },
    "get_integration": None,
    "update_integration": {"name": "taken over", "token": "planted"},
    "delete_integration": None,
    "check_integration": None,
    "list_clusters": None,
    "get_cluster": None,
    "get_cluster_info": None,
    "list_cluster_resources": None,
    "get_pod_logs": None,
    "get_cluster_usage": None,
    "list_cluster_addons": None,
    "list_helm_releases": None,
    "scale_workload": {"replicas": 0},
    "restart_workload": None,
    "delete_pod": None,
    "apply_manifest": {"manifest": "kind: Namespace", "dry_run": False},
    "exec_in_pod": {"command": "id"},
    "set_deployment_protection": {"protected": False},
    "set_deployment_approval_requirement": {"requires_approval": False},
    "list_dashboards": None,
    "create_dashboard": lambda refs: {"name": "planted", "project": refs["project"]},
    "query_chart_data": None,  # no B id in it: scoped by the caller's own reach
    "get_dashboard": None,
    "rename_dashboard": {"name": "taken over"},
    "delete_dashboard": None,
    "add_dashboard_chart": {"type": "bar", "query": {"metric": "deployments"}},
    "update_dashboard_chart": {"type": "bar", "query": {"metric": "deployments"}},
    "delete_dashboard_chart": None,
    "place_dashboard_charts": {"layouts": {}},
    "list_deployment_regions": None,
    "list_governance_templates": None,
    "list_governance_policies": None,
    "create_governance_policy": lambda refs: {
        "name": "planted",
        "template_key": "aws-orphaned-ebs",
        "project": refs["project"],
    },
    "get_governance_policy": None,
    "update_governance_policy": {"name": "taken over"},
    "delete_governance_policy": None,
    "run_governance_policy": None,
    "list_governance_policy_runs": None,
    "list_workflows": None,
    "create_workflow": lambda refs: {
        "name": "planted",
        "project": refs["project"],
        "definition": {"environments": {}},
    },
    "get_workflow": None,
    "replace_workflow": lambda refs: {
        "name": "taken over",
        "project": refs["project"],
        "definition": {"environments": {}},
    },
    "delete_workflow": None,
    "run_workflow": {"action": "plan"},
    "list_workflow_runs": None,
    "get_workflow_run": None,
    "advance_workflow_run": None,
    "cancel_workflow_run": None,
    "approve_workflow_step": None,
    "reject_workflow_step": None,
    "retry_workflow_step": None,
    "assistant_agui": {"threadId": "t", "runId": "r", "messages": []},
    "stop_run": None,
    "list_notices": None,
    "unread_notices": None,
    "get_notice": None,
    "set_notice_state": {"state": "read"},
    "get_model_connection": None,
    "save_model_connection": {"kind": "openai_api", "secret": "sk-planted"},
    "delete_model_connection": None,
    "get_look": None,
    "update_look": {"avatar": "orange"},
    "list_conversations": None,
    "get_conversation": None,
    "save_conversation": {"title": "planted", "messages": [{"id": "m", "role": "user"}]},
    "delete_conversation": None,
    "import_deployment": lambda refs: {
        "name": "planted",
        "stack": "b-stack",
        "project": refs["project"],
        "environment": refs["environment"],
        "import_blocks": [{"address": "aws_s3_bucket.b", "id": "b"}],
    },
}
# Sent on every call: deployment actions refuse a request without one (422).
IDEMPOTENT = {"Idempotency-Key": "cross-tenant-suite"}


def _planted_account(refs):
    binding = {"project": refs["project"], "environment": refs["environment"]}
    return {
        "provider": "custom",
        "name": "planted",
        "credentials": {"K": "v"},
        "bindings": [binding],
    }


def _body(op, refs):
    body = COVERED[op]
    return body(refs) if callable(body) else body


# Inside A's own workspace, A's callers that hold grants there (members get 403 first).
GRANTED = ("owner", "api_key")

# A's callers: an owner, a plain member, a platform-wide v1 owner member, A's API key.
CALLERS = ("owner", "member", "v1_owner", "api_key")


def _member(db, workspace_id, user, is_owner=False):
    db.add(WorkspaceMemberRow(workspace_id=workspace_id, user_id=user.id, is_owner=is_owner))


def _api_key(db, user, workspace_id, name):
    """Keys are minted inside a workspace (v1 stamps the one it resolved)."""
    bind_workspace(db, workspace_id)
    try:
        return users.create_api_key(db, user.id, name)
    finally:
        db.info.pop(SCOPE)


@pytest.fixture
def tenants(sqlite_db, make_user):
    a, b = uuid.uuid4(), uuid.uuid4()
    sqlite_db.add_all(
        [WorkspaceRow(id=a, slug="ws-a", name="A"), WorkspaceRow(id=b, slug="ws-b", name="B")]
    )
    owner, owner_h = make_user("alice")
    plain, plain_h = make_user("amy")
    v1_owner, v1_owner_h = make_user("v1_owner_a", roles=("owner",), squads=("*",))
    bob, _ = make_user("bob")
    for user, is_owner in ((owner, True), (plain, False), (v1_owner, False)):
        _member(sqlite_db, a, user, is_owner)
    _member(sqlite_db, b, bob, is_owner=True)
    b_project = ProjectRow(workspace_id=b, slug="b-proj", name="B project")
    b_env = EnvironmentRow(workspace_id=b, slug="b-env", name="B env")
    sqlite_db.add_all([b_project, b_env, Stack(stack_name="b-stack", workspace_id=b)])
    sqlite_db.add(ProjectRow(workspace_id=a, slug="a-proj", name="A project"))
    sqlite_db.commit()
    _, raw = _api_key(sqlite_db, owner, a, "ci")
    headers = {"owner": owner_h, "member": plain_h, "v1_owner": v1_owner_h}
    headers["api_key"] = {"Authorization": f"Bearer {raw}"}
    refs = {"project": str(b_project.id), "environment": str(b_env.id)}
    # B's cloud account binding, as an inventory names it (provider, legacy id, kind).
    refs |= {"provider": "aws", "binding_id": "1", "resource": "instances"}
    refs |= _b_access(sqlite_db, b, bob)
    return {"a": a, "b": b, "headers": headers, "b_refs": refs}


def _b_access(db, b, bob):
    """B's role, member, binding, invitation (to someone outside A) and key."""
    role = WorkspaceRoleRow(workspace_id=b, key="b-role", name="B role", permissions=[])
    db.add(role)
    db.flush()
    member = db.query(WorkspaceMemberRow).filter_by(workspace_id=b, user_id=bob.id).one()
    binding = RoleBindingRow(member_id=member.id, role_id=role.id)
    token = "sldinv_b-token"
    invitation = InvitationRow(
        workspace_id=b,
        email="carol@example.com",
        role_id=role.id,
        token_hash=token_hash(token),
        expires_at=utc_now() + timedelta(days=1),
        invited_by=bob.id,
    )
    account = CloudAccountRow(
        workspace_id=b, provider="custom", name="b-account", mode="credentials", status="unchecked"
    )
    # B's look and logo: A must neither read nor change them.
    brand = WorkspaceBrandingRow(
        workspace_id=b,
        platform_name="B Cloud",
        logo=b"b-logo",
        logo_type="image/png",
        logo_sha="b0b0b0b0",
    )
    # Bob's photo: only B's members may see it.
    photo = UserAvatarRow(user_id=bob.id, content_type="image/png", data=b"bob-photo")
    db.add_all([binding, invitation, account, brand, photo])
    db.flush()
    db.add(
        CloudAccountBindingRow(
            workspace_id=b, account_id=account.id, provider="custom", all_projects=True, legacy_id=1
        )
    )
    db.commit()
    key, _ = _api_key(db, bob, b, "b-key")
    mcp_token, _ = mcp_tokens.issue(db.connection(), b, bob.id, "b-mcp")
    db.commit()
    return {
        "role": str(role.id),
        "member": str(member.id),
        "username": bob.username,
        "binding": str(binding.id),
        "invitation": str(invitation.id),
        "key": str(key.id),
        "token": token,
        "account": str(account.id),
        "token_id": str(mcp_token),
        "policy_id": str(_b_opa_policy(db, b)),
        **_b_schedule(db, b, bob),
        **_b_deployment(db, b, bob),
        **_b_rows(db, b, bob),
    }


def _b_rows(db, b, bob):
    """B's budget (one row per resource that has no seed of its own above)."""
    from src.budgets.infrastructure.models import Budget
    from src.integrations.infrastructure.models import Integration

    budget = Budget(workspace_id=b, squad="b", amount=10)
    scan = _b_scan(b)
    integration = Integration(workspace_id=b, name="b-git", provider="github", token="x")
    cluster = CloudAccountRow(
        workspace_id=b,
        provider="kubernetes",
        name="b-k8s",
        mode="credentials",
        status="unchecked",
        settings={"server": "https://b", "ca_cert": "x"},
    )
    db.add_all([budget, integration, cluster, scan, *_b_dashboard(b), *_b_assistant(b, bob)])
    db.commit()
    return (
        _b_workflow(db, b)
        | _b_webhooks(db, b, bob)
        | {
            "conversation_id": "b-chat",
            "notice_id": "bnotice",
            "run_id": "b-run",
            "scan_id": str(scan.id),
            "budget_id": str(budget.id),
            "integration_id": str(integration.id),
            "cluster_id": str(cluster.id),
            "namespace": "default",
            "kind": "deployments",
            "pod": "web-0",
            "name": "web",
            "dashboard_id": "bboard",
            "chart_id": "bchart",
        }
    )


def _b_assistant(b, bob):
    """Bob's saved chat and an open notice of B."""
    from src.assistant.infrastructure.models import ConversationRow, NoticeRow

    now = utc_now()
    chat = ConversationRow(
        workspace_id=b, user_id=bob.id, id="b-chat", title="b", messages=[], updated_at=now
    )
    notice = NoticeRow(
        workspace_id=b,
        id="bnotice",
        kind="drift",
        key="b",
        squad="b",
        severity="low",
        status="open",
        title="b",
        body="b",
        evidence={},
        facts={},
        first_seen=now,
        last_seen=now,
    )
    return [chat, notice]


def _b_webhooks(db, b, bob):
    from src.webhooks.infrastructure.models import Webhook, WebhookDelivery, WebhookTrigger

    now, sealed = utc_now(), encrypt("https://b.example/x")
    hook = Webhook(
        workspace_id=b,
        name="b",
        kind="webhook",
        config=encrypt('{"url": "https://b.example/x"}'),
        secret=sealed,
        topics=[],
        enabled=True,
        created_at=now,
    )
    trigger = WebhookTrigger(
        workspace_id=b,
        name="b",
        secret=sealed,
        target_kind="deployment",
        target_id=1,
        action="plan",
        created_by=bob.id,
        created_at=now,
    )
    db.add_all([hook, trigger])
    db.flush()
    sent = WebhookDelivery(
        workspace_id=b, webhook_id=hook.id, event_key="b", payload={"event": "b"}, created_at=now
    )
    db.add(sent)
    db.commit()
    return {
        "webhook_id": str(hook.id),
        "delivery_id": str(sent.id),
        "webhook_trigger_id": str(trigger.id),
    }


def _b_scan(b):
    from src.scans.infrastructure.models import ScanResult

    return ScanResult(
        workspace_id=b, provider="iac", scanner="checkov", squad="b", environment="static"
    )


def _b_workflow(db, b):
    from src.workflows.infrastructure.models import Workflow, WorkflowRun, WorkflowRunNode

    flow = Workflow(workspace_id=b, name="b-flow", squad="b", definition={"environments": {}})
    db.add(flow)
    db.flush()
    run = WorkflowRun(workspace_id=b, workflow_id=flow.id, squad="b", status="RUNNING")
    db.add(run)
    db.flush()
    db.add(WorkflowRunNode(workspace_id=b, run_id=run.id, key="gate", status="FAILED"))
    db.commit()
    return {"workflow_id": str(flow.id), "workflow_run_id": str(run.id), "node_key": "gate"}


def _b_dashboard(b):
    from src.dashboards.infrastructure.models import DashboardChartRow, DashboardRow

    board = DashboardRow(id="bboard", workspace_id=b, name="B", squad="b", created_at=utc_now())
    chart = DashboardChartRow(
        id="bchart",
        workspace_id=b,
        dashboard_id="bboard",
        spec={},
        layout={},
        created_by=0,
        created_at=utc_now(),
    )
    return [board, chart]


def _b_deployment(db, b, bob):
    """B's deployment of b-stack and its task."""
    from src.deploy.infrastructure.models import Deploy
    from src.tasks.infrastructure.models import CeleryTaskMeta, Tasks

    row = Deploy(
        workspace_id=b,
        name="b-dep",
        stack_name="b-stack",
        squad="b",
        environment="b-env",
        username=bob.username,
        user_id=bob.id,
        task_id="b-task",
        variables={"secret": "x"},
    )
    db.add(row)
    db.flush()
    task = Tasks(
        workspace_id=b,
        task_id="b-task",
        task_name="b",
        deploy_id=row.id,
        username=bob.username,
        squad="b",
        action="Apply",
    )
    db.add_all([task, CeleryTaskMeta(task_id="b-task", status="FAILURE")])
    db.commit()
    stack = db.query(Stack).filter_by(workspace_id=b, stack_name="b-stack").one()
    return {"deployment_id": str(row.id), "task_id": "b-task", "stack_id": str(stack.id)}


def _b_schedule(db, b, bob):
    """B's governance policy and a schedule on it."""
    from src.policies.infrastructure.models import Policy
    from src.scheduler.infrastructure.models import Schedule

    policy = Policy(workspace_id=b, name="b-gov", template_key="t", squad="b")
    db.add(policy)
    db.flush()
    schedule = Schedule(
        workspace_id=b,
        target_kind="policy",
        target_id=policy.id,
        squad="b",
        action="custodian",
        cron="0 3 * * *",
        created_by=bob.id,
    )
    db.add(schedule)
    db.commit()
    return {
        "gov_policy": str(policy.id),
        "governance_policy_id": str(policy.id),
        "schedule_id": str(schedule.id),
    }


def _b_opa_policy(db, b):
    from src.opa_policies.infrastructure.models import OpaPolicyRow

    row = OpaPolicyRow(workspace_id=b, name="b-policy", rego="deny contains 1 if false")
    db.add(row)
    db.commit()
    return row.id


# Public sign-in: the parameter is a provider name, there is no tenant data behind it.
# /platform: global rows (users, the v1 role catalogue), walked by test_v2_platform.py.
# Per user, not per workspace: their own tests (test_sso_link) cover cross-user access.
# Not B's resources by id: a PUT with a client-chosen id saves the caller's own chat; a
# run id is an in-memory run of the caller (and the stop needs a configured assistant).
CALLER_KEYED = frozenset({"save_conversation", "stop_run"})
# receive_webhook is public: a wrong secret is a 401 for everybody (test_webhook_triggers.py).
NO_TENANT = frozenset(
    {
        "receive_webhook",
        "start_sso",
        "finish_sso",
        "start_sso_link",
        "finish_sso_link",
        "unlink_my_sso_identity",
    }
)


def _is_platform(path: str) -> bool:
    return path.startswith("/platform/")


def _parametrised_operations(client):
    paths = client.get(f"{PREFIX}/openapi.json").json()["paths"]
    return (
        (path, method, op["operationId"])
        for path, item in paths.items()
        if "{" in path and not _is_platform(path)
        for method, op in item.items()
        if method in {"get", "post", "put", "patch", "delete"}
        and op["operationId"] not in NO_TENANT
    )


def _snapshot(db, workspace_id):
    """Everything of B a write could touch: its row, its members, its tenant rows."""
    db.expire_all()
    row = db.get(WorkspaceRow, workspace_id)
    members = db.execute(
        select(func.count()).where(WorkspaceMemberRow.workspace_id == workspace_id)
    ).scalar()
    hex_id = workspace_id.hex  # SQLite stores Uuid as 32 hex characters
    counts = {
        t: db.execute(
            text(f"SELECT count(*) FROM {t} WHERE workspace_id = :w"), {"w": hex_id}
        ).scalar()
        for t in TENANT_TABLES
    }
    names = sorted(
        (type(r).__name__, r.name)
        for model in (ProjectRow, EnvironmentRow)
        for r in db.query(model).filter(model.workspace_id == workspace_id)
    )
    return (row.name, row.slug, row.status, members, counts, names, _access(db, workspace_id))


def _access(db, workspace_id):
    """Roles, owners, bindings, invitations and keys of B, with every field a write moves."""
    roles = sorted(
        (r.key, r.name, tuple(r.permissions or []))
        for r in db.query(WorkspaceRoleRow).filter_by(workspace_id=workspace_id)
    )
    members = db.query(WorkspaceMemberRow).filter_by(workspace_id=workspace_id).all()
    owners = sorted((m.user_id, m.is_owner) for m in members)
    bindings = (
        db.query(RoleBindingRow)
        .filter(RoleBindingRow.member_id.in_([m.id for m in members]))
        .count()
    )
    invitations = sorted(
        (i.email, i.accepted_at is None)
        for i in db.query(InvitationRow).filter_by(workspace_id=workspace_id)
    )
    keys = sorted(
        (k.name, k.key_hash, bool(k.revoked))
        for k in db.query(ApiKey).filter(ApiKey.workspace_id == workspace_id)
    )
    brand = db.get(WorkspaceBrandingRow, workspace_id)
    look = (brand.preset, brand.platform_name, brand.logo, brand.logo_sha)
    return roles, owners, bindings, invitations, keys, look


def _url(path, ws_ref, refs):
    filled = path.replace("{ws}", ws_ref)
    for name, value in refs.items():
        filled = filled.replace("{" + name + "}", value)
    assert "{" not in filled, f"seed B's id for {filled} in tenants() and b_refs"
    return PREFIX + filled


def test_every_parametrised_route_is_covered(v2_client):
    missing = {op for _, _, op in _parametrised_operations(v2_client)} - set(COVERED)
    assert not missing, f"add these operations to the cross-tenant suite: {missing}"


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("b_ref", ["id", "slug"])
def test_callers_of_a_get_404_on_b_and_write_nothing(v2_client, tenants, sqlite_db, caller, b_ref):
    ref = str(tenants["b"]) if b_ref == "id" else "ws-b"
    before = _snapshot(sqlite_db, tenants["b"])
    assert before[4]["stacks"] == 1
    refs = tenants["b_refs"] | ({"project": "b-proj"} if b_ref == "slug" else {})
    for path, method, op in _parametrised_operations(v2_client):
        url = _url(path, ref, refs)
        headers = tenants["headers"][caller] | IDEMPOTENT
        response = v2_client.request(method.upper(), url, json=_body(op, refs), headers=headers)
        assert response.status_code == 404, (caller, method, path, response.text)
        assert response.json()["error"]["code"] == "NOT_FOUND"
    assert _snapshot(sqlite_db, tenants["b"]) == before
    assert _celery_meta_of_b(sqlite_db) == 1  # not a tenant table: checked on its own


def _celery_meta_of_b(db):
    from src.tasks.infrastructure.models import CeleryTaskMeta

    return db.query(CeleryTaskMeta).filter_by(task_id="b-task").count()


@pytest.mark.parametrize("caller", GRANTED)
def test_b_resources_named_inside_a_are_404(v2_client, tenants, sqlite_db, caller):
    """A's own workspace in the path, B's project or environment ids after it."""
    before = _snapshot(sqlite_db, tenants["b"])
    refs = tenants["b_refs"]
    nested = [
        (path, method, op)
        for path, method, op in _parametrised_operations(v2_client)
        if "{" in path.replace("{ws}", "")
    ]
    assert nested, "no nested operations found"
    planted = {"name": "planted", "project": refs["project"]}
    calls = [(m, p, _body(op, refs)) for p, m, op in nested if op not in CALLER_KEYED]
    calls.append(("post", "/workspaces/{ws}/environments", planted))
    calls.append(("post", "/workspaces/{ws}/cloud-accounts", _planted_account(refs)))
    for method, path, body in calls:
        url = _url(path, str(tenants["a"]), refs)
        headers = tenants["headers"][caller] | IDEMPOTENT
        response = v2_client.request(method.upper(), url, json=body, headers=headers)
        assert response.status_code == 404, (caller, method, path, response.text)
    assert _snapshot(sqlite_db, tenants["b"]) == before


@pytest.mark.parametrize("caller", CALLERS)
def test_callers_of_a_reach_a(v2_client, tenants, caller):
    """Control: the same calls on A succeed, so the 404s above are about the tenant."""
    url = f"{PREFIX}/workspaces/{tenants['a']}"
    assert v2_client.get(url, headers=tenants["headers"][caller]).status_code == 200


@pytest.mark.parametrize("caller", CALLERS)
def test_lists_never_show_b(v2_client, tenants, caller):
    items = v2_client.get(f"{PREFIX}/workspaces", headers=tenants["headers"][caller]).json()
    assert [w["slug"] for w in items["items"]] == ["ws-a"]


def test_a_key_whose_user_left_its_workspace_reaches_none(v2_client, tenants, sqlite_db):
    """Every key has a workspace now (legacy ones were backfilled to default)."""
    owner = users.get_user_by_username(sqlite_db, "alice")
    _, raw = _api_key(sqlite_db, owner, tenants["a"], "legacy")
    sqlite_db.query(WorkspaceMemberRow).filter_by(user_id=owner.id).delete()
    sqlite_db.commit()
    headers = {"Authorization": f"Bearer {raw}"}
    assert v2_client.get(f"{PREFIX}/workspaces/{tenants['a']}", headers=headers).status_code == 404
    assert v2_client.get(f"{PREFIX}/workspaces", headers=headers).json()["items"] == []
    created = v2_client.post(f"{PREFIX}/workspaces", json={"name": "x"}, headers=headers)
    assert created.status_code == 403


def test_a_revoked_key_is_rejected(v2_client, tenants, sqlite_db):
    owner = users.get_user_by_username(sqlite_db, "alice")
    key, raw = _api_key(sqlite_db, owner, tenants["a"], "old")
    users.revoke_api_key(sqlite_db, owner.id, key.id)
    response = v2_client.get(f"{PREFIX}/me", headers={"Authorization": f"Bearer {raw}"})
    assert response.status_code == 401
