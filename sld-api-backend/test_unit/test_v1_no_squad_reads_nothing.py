# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""v1 reads scoped by squad: no squad is nothing, never every squad.

A user invited through v2 has no v1 squads; `if squads:` once read [] as "no filter"
and showed them every squad's FinOps totals, governance policies and schedules.
"""

from src.deploy.infrastructure import repositories as deployments
from src.deploy.infrastructure.models import Deploy
from src.policies.infrastructure import repositories as policies
from src.policies.infrastructure.models import Policy
from src.scheduler.infrastructure import repositories as schedules
from src.scheduler.infrastructure.models import Schedule


def test_an_empty_squad_list_reads_nothing(v1_db):
    v1_db.add(
        Deploy(
            name="d",
            stack_name="s",
            squad="payments",
            environment="dev",
            username="u",
            user_id=1,
            task_id="t",
        )
    )
    policy = Policy(name="p", template_key="t", squad="payments")
    v1_db.add(policy)
    v1_db.flush()
    v1_db.add(
        Schedule(
            target_kind="policy",
            target_id=policy.id,
            squad="payments",
            action="custodian",
            cron="0 3 * * *",
            created_by=1,
        )
    )
    v1_db.commit()
    assert deployments.cost_summary_by_squad(v1_db, []) == []
    assert policies.list_policies(v1_db, squad=[]) == []
    assert schedules.list_schedules(v1_db, squad=[]) == []
    assert [r["squad"] for r in deployments.cost_summary_by_squad(v1_db, None)] == ["payments"]
    assert len(policies.list_policies(v1_db, squad=["payments"])) == 1
