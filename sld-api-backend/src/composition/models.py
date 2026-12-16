# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Every ORM model of the API, imported once: the API and the schedule dispatcher both
need the whole mapper registry (create_all, relationships across contexts)."""

from src.activity_logs.infrastructure import models as model_activity
from src.appsettings.infrastructure import models as model_appsettings
from src.assistant.infrastructure import models as model_assistant
from src.aws.infrastructure import models as model_aws
from src.azure.infrastructure import models as model_azure
from src.budgets.infrastructure import models as model_budgets
from src.cloud_accounts.infrastructure import models as model_cloud_accounts
from src.custom_providers.infrastructure import models as model_custom_provider
from src.dashboards.infrastructure import models as model_dashboards
from src.deploy.infrastructure import models as model_deploy
from src.deploy.infrastructure import power_states as model_power_states
from src.gcp.infrastructure import models as model_gcp
from src.identity.infrastructure import cli_grants as model_cli_grants
from src.identity.infrastructure import models as model_identity
from src.identity.infrastructure import sso_models as model_sso
from src.integrations.infrastructure import models as model_integrations
from src.policies.infrastructure import models as model_policies
from src.roles.infrastructure import models as model_roles
from src.scans.infrastructure import models as model_scans
from src.scheduler.infrastructure import models as model_scheduler
from src.stack_forms.infrastructure import models as model_stack_forms
from src.stacks.infrastructure import models as model_stacks
from src.tasks.infrastructure import models as model_tasks
from src.tenancy.infrastructure import invitation_models as model_invitations
from src.tenancy.infrastructure import models as model_tenancy
from src.users.infrastructure import models as model_users
from src.webhooks.infrastructure import models as model_webhooks
from src.workflows.infrastructure import models as model_workflows

# Every model here is imported so tenancy_bootstrap's create_all, which runs under its
# advisory lock (two replicas never race on an old database), sees all the tables.
MODELS = (
    model_users,
    model_activity,
    model_stacks,
    model_stack_forms,
    model_deploy,
    model_power_states,
    model_tasks,
    model_aws,
    model_azure,
    model_cloud_accounts,
    model_gcp,
    model_custom_provider,
    model_integrations,
    model_workflows,
    model_scans,
    model_appsettings,
    model_budgets,
    model_roles,
    model_scheduler,
    model_policies,
    model_assistant,
    model_dashboards,
    model_tenancy,
    model_identity,
    model_cli_grants,
    model_sso,
    model_invitations,
    model_webhooks,
)
