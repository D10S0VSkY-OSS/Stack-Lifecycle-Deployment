# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
)

from config.database import Base
from src.shared_kernel.infrastructure.tenant import (
    environment_column,
    project_column,
    tenancy_only,
    workspace_column,
)


class Deploy(Base):
    __tablename__ = "deployments"
    workspace_id = workspace_column()
    project_id = project_column()
    environment_id = environment_column()
    # Remote state key; legacy rows keep {stack}-{squad}-{env}-{name}.
    state_key = tenancy_only(Column(String(300)))
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36))
    name = Column(String(100))
    action = Column(String(100))
    start_time = Column(String(100))
    destroy_time = Column(String(100))
    stack_name = Column(String(100))
    stack_branch = Column(String(100))
    created_at = Column(DateTime, default=datetime.datetime.now())
    updated_at = Column(DateTime)
    user_id = Column(Integer)
    username = Column(String(50), nullable=False)
    squad = Column(String(50), nullable=False)
    variables = Column(JSON)
    tags = Column(JSON)
    environment = Column(String(50))
    tfvar_file = Column(String(50))
    project_path = Column(String(500))
    # Estimated monthly cost from the last successful plan:
    # {"monthly": float, "currency": str, "breakdown": [...], "note": str}.
    cost = Column(JSON, nullable=True)
    # Per-deployment Terraform/IaC version override (null = use the stack's).
    tf_version = Column(String(50), nullable=True)
    # Optional per-deployment webhook: lifecycle events (apply/destroy/plan/drift
    # started/finished) are POSTed here (in addition to any global event sinks).
    webhook_url = Column(String(500), nullable=True)
    # Result of the last drift check: True = drift detected, False = in sync,
    # null = never checked. drift_checked_at records when it last ran.
    drift = Column(Boolean, nullable=True)
    drift_checked_at = Column(DateTime, nullable=True)
    # Provenance: when a deployment was created by a workflow run, link back to it
    # (run id + the node key in the DAG). Null for normal, standalone deployments.
    workflow_run_id = Column(Integer, nullable=True, index=True)
    workflow_node_key = Column(String(100), nullable=True)
    # Protection: when true the deployment can't be changed/destroyed/deleted
    # until it's unprotected (guards against accidental teardown of prod infra).
    protected = Column(Boolean, nullable=True, default=False)
    # Brownfield import: the import {} blocks ({address, id}) this deployment
    # was created from (action="Import"). Null for normal deployments.
    import_blocks = Column(JSON, nullable=True)
    # Requires an Infrastructure-role admin to approve before an apply runs.
    requires_approval = Column(Boolean, nullable=True, default=False)
    approved = Column(Boolean, nullable=True, default=False)
    approved_by = Column(String(50), nullable=True)
    # Last OPA decision (opa_policies/domain/decision_record.py); null = never judged.
    policy_decision = Column(JSON, nullable=True)
    # on | off | partial | unknown; null = never powered (deploy/domain/power.py)
    power_status = Column(String(10), nullable=True)
    # Names are per workspace: one taken in another workspace neither conflicts nor shows.
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "squad", "environment", "name", "stack_name", name="uq_deploy_name"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "stack_name"],
            ["stacks.workspace_id", "stacks.stack_name"],
            name="fk_deploy_stack",
        ),
    )
