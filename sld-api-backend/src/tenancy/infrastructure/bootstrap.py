# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""tenancy_bootstrap: schema and data steps.

One transaction under an advisory lock, so only one replica migrates. Each step runs once
(marker table schema_steps). Any error stops startup with the step name: unlike
_ensure_columns in main.py, nothing is swallowed.
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy import (
    Column,
    DateTime,
    Engine,
    MetaData,
    String,
    Table,
    select,
    text,
)
from sqlalchemy.engine import Connection

from config.database import Base
from src.assistant.infrastructure import workspace_credentials
from src.assistant.infrastructure.look_migration import add_look_wear_columns
from src.branding.infrastructure.models import WorkspaceBrandingRow
from src.cloud_accounts.infrastructure.migration import (
    check_binding_scope,
    migrate_provider_tables,
)
from src.deploy.infrastructure.power_states import add_power_status_column
from src.identity.infrastructure import role_migration as p3
from src.identity.infrastructure.role_rename import retire_legacy_role_keys
from src.identity.infrastructure.role_rollout import StepDeferred
from src.identity.infrastructure.role_rows import (
    free_system_keys,
    refresh_system_roles,
    refresh_v1_master,
)
from src.opa_policies.infrastructure.decision_store import add_policy_decision_column
from src.scans.infrastructure.scanner_migration import rename_account_scanner
from src.scheduler.infrastructure import migration as p8
from src.shared_kernel.domain.clock import utc_now
from src.shared_kernel.infrastructure.tenant import TENANT_TABLES
from src.stacks.infrastructure.migration import add_icon_column
from src.tenancy.domain.workspace import ACTIVE
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure import squad_migration as p2
from src.tenancy.infrastructure.account_migration import (
    add_workspace_columns,
    scope_cloud_accounts,
    scope_stack_forms,
)
from src.tenancy.infrastructure.legacy_rows import DEFAULT_SLUG
from src.tenancy.infrastructure.models import WorkspaceMemberRow, WorkspaceRow
from src.tenancy.infrastructure.settings_migration import (
    add_cloud_view_columns,
    add_invitation_environment,
    add_locale_columns,
    add_project_term_columns,
)
from src.tenancy.infrastructure.unique_swaps import swap_budget_unique, swap_uniques

log = logging.getLogger(__name__)

LOCK_KEY = 0x534C44544E4E54  # "SLDTNNT": the one advisory lock of this bootstrap

schema_steps = Table(
    "schema_steps",
    MetaData(),
    Column("step", String(100), primary_key=True),
    Column("applied_at", DateTime, nullable=False),
)


class TenancyBootstrapError(RuntimeError):
    pass


def _create_tenancy_tables(conn: Connection) -> None:
    for table in (WorkspaceRow.__table__, WorkspaceMemberRow.__table__):
        table.create(conn, checkfirst=True)


def _create_branding_table(conn: Connection) -> None:
    WorkspaceBrandingRow.__table__.create(conn, checkfirst=True)


def _add_workspace_columns(conn: Connection) -> None:
    add_workspace_columns(conn, TENANT_TABLES)


def _has_rows(conn: Connection, table: str) -> bool:
    return conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1")).first() is not None


def _create_default_workspace(conn: Connection) -> None:
    """Only an install with users or tenant data gets one; a fresh one starts empty."""
    if not any(_has_rows(conn, table) for table in ("users", *TENANT_TABLES)):
        log.info("tenancy: fresh database, no default workspace")
        return
    if legacy_rows.default_workspace_id(conn):
        return
    workspace_id = uuid.uuid4()
    conn.execute(
        WorkspaceRow.__table__.insert().values(
            id=workspace_id, slug=DEFAULT_SLUG, name="Default", status=ACTIVE, created_at=utc_now()
        )
    )
    legacy_rows.pin_default(conn, workspace_id)
    log.info("tenancy: created the default workspace")


# Doc section 6 (1 and 2 are the lock and the marker table themselves). Append only:
# a name, once applied somewhere, must keep meaning the same step.
STEPS: tuple[tuple[str, Callable[[Connection], None]], ...] = (
    ("p1_03_tenancy_tables", _create_tenancy_tables),
    ("p1_03_workspace_columns", _add_workspace_columns),
    ("p1_04_default_workspace", _create_default_workspace),
    # Placed early on purpose (pending steps run in this order): later steps read the pin.
    ("p5_11_pin_default_workspace", legacy_rows.pin_legacy_default),
    ("p2_03_project_columns", p2.add_project_columns),
    # Again: data written after p1_04 on a database that was fresh then.
    ("p2_04_default_workspace", _create_default_workspace),
    ("p2_05_projects", p2.create_projects),
    ("p2_06_environments", p2.create_environments),
    ("p2_07_backfill_ids", p2.backfill_ids),
    # Early too: members and bindings below read today's role keys.
    ("p10_01_professional_role_keys", retire_legacy_role_keys),
    ("p2_08_members", p2.join_members),
    ("p2_10_state_keys", p2.fill_state_keys),
    ("p2_10_require_workspace", p2.require_workspace),
    ("p3_01_api_key_roles", p3.add_api_key_role),
    ("p3_02_system_roles", p3.seed_system_roles),
    ("p3_03_custom_roles", p3.migrate_custom_roles),
    ("p3_04_role_bindings", p3.bind_members),
    ("p3_05_cloud_account_workspaces", scope_cloud_accounts),
    ("p4_01_stack_form_workspaces", scope_stack_forms),
    ("p5_09_cloud_accounts", migrate_provider_tables),
    ("p5_10_binding_scope_check", check_binding_scope),
    ("p9_01_workspace_branding", _create_branding_table),
    ("p6_01_unique_per_workspace", swap_uniques),
    ("p6_02_assistant_credentials", workspace_credentials.ensure_all),
    ("p7_01_deploy_policy_decision", add_policy_decision_column),
    ("p8_01_schedule_owner_and_due", p8.add_schedule_owner_and_due),
    ("p8_02_retire_schedule_bot", p8.retire_schedule_bot),
    ("p8_03_budget_unique_per_workspace", swap_budget_unique),
    ("p8_04_v1_master_enforce", refresh_v1_master),
    ("p8_05_stack_icon", add_icon_column),
    ("p8_06_power_status", add_power_status_column),
    ("p8_06_system_roles_power", refresh_system_roles),
    ("p8_06_v1_master_power", refresh_v1_master),
    # Not behind SLD_ROLE_KEYS_MIGRATE: a custom role must never hold a system key.
    ("p10_02_free_system_role_keys", free_system_keys),
    ("p11_01_workspace_project_term", add_project_term_columns),
    ("p11_02_cloud_view", add_cloud_view_columns),
    ("p11_03_locale", add_locale_columns),
    ("p12_01_assistant_look_wear", add_look_wear_columns),
    ("p13_01_invitation_environment", add_invitation_environment),
    ("p14_01_account_scanner_name", rename_account_scanner),
)


def _postgres_lock(conn: Connection) -> None:
    conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})


def _no_lock(_conn: Connection) -> None:
    """SQLite, unit tests only: one writer by construction."""


LOCKS: dict[str, Callable[[Connection], None]] = {"postgresql": _postgres_lock, "sqlite": _no_lock}


def _run_step(conn: Connection, name: str, step: Callable[[Connection], None]) -> bool:
    """Apply and mark one step; False when it asked to wait (not marked, tried next boot)."""
    try:
        with conn.begin_nested():  # a deferred step leaves nothing behind
            step(conn)
    except StepDeferred as wait:
        log.warning("tenancy: %s deferred: %s", name, wait)
        return False
    except Exception as err:
        raise TenancyBootstrapError(f"tenancy bootstrap step {name} failed: {err}") from err
    conn.execute(schema_steps.insert().values(step=name, applied_at=utc_now()))
    log.info("tenancy: applied %s", name)
    return True


def tenancy_bootstrap(engine: Engine) -> list[str]:
    """Apply the pending steps; answer their names (empty when already up to date)."""
    lock = LOCKS.get(engine.dialect.name)
    if lock is None:
        raise TenancyBootstrapError(f"multi-tenancy needs PostgreSQL, not {engine.dialect.name}")
    with engine.begin() as conn:
        lock(conn)
        # Under the lock, so two replicas starting on an old database never race on it.
        Base.metadata.create_all(conn)
        schema_steps.create(conn, checkfirst=True)
        done = set(conn.execute(select(schema_steps.c.step)).scalars())
        pending = [(name, step) for name, step in STEPS if name not in done]
        applied = [name for name, step in pending if _run_step(conn, name, step)]
    return applied
