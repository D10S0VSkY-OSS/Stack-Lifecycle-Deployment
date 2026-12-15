# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where v1's job dispatch asks the workspace's policies (push_task._send_job)."""

from functools import cache

from fastapi import HTTPException
from sqlalchemy.orm import Session

from src.opa_policies.application.admission import admit, workspace_bundle
from src.opa_policies.domain.decision_record import (
    ADMISSION,
    ALLOWED,
    DENIED,
    UNAVAILABLE,
    decision_record,
)
from src.opa_policies.domain.verdict import PolicyUnavailableError
from src.opa_policies.infrastructure.decision_store import record_admission
from src.opa_policies.infrastructure.opa_client import opa_from_env
from src.opa_policies.infrastructure.sql_policies import SqlOpaPolicies
from src.shared.contracts.tasks import TaskName

# Task name -> (action shown to policies, the job applies). Others are not judged.
JUDGED = {
    TaskName.DEPLOY: ("apply", True),
    TaskName.PLAN: ("plan", False),
    # Power changes running resources: fail closed like apply (its stamp goes unused).
    TaskName.POWER_OFF: ("power_off", True),
    TaskName.POWER_ON: ("power_on", True),
}


@cache
def _engine():
    return opa_from_env()


def admitted(db: Session, task: str, params):
    """The params with the plan-gate version, or HTTPException 403/503."""
    judged = JUDGED.get(task)
    if judged is None:
        return params
    action, applies = judged
    bundle = workspace_bundle(SqlOpaPolicies(db, params.workspace_id_uuid))
    try:
        admission = admit(_engine(), bundle, params, action, applies)
    except PolicyUnavailableError as error:  # fail closed
        record = decision_record(UNAVAILABLE, [str(error)], bundle.version, ADMISSION)
        record_admission(db, params, record, commit=True)
        raise HTTPException(
            status_code=503, detail=f"POLICY_UNAVAILABLE: apply refused ({error})"
        ) from error
    denies = admission.verdict.denies
    if admission.judged:  # a plan without a verdict leaves the last decision as it is
        record = decision_record(DENIED if denies else ALLOWED, denies, bundle.version, ADMISSION)
        record_admission(db, params, record, commit=bool(denies))
    if denies:
        raise HTTPException(status_code=403, detail=f"POLICY_DENIED: {'; '.join(denies)}")
    return params.model_copy(update={"policy_gate": admission.gate_version})
