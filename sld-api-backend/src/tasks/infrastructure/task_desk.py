# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Task results from Celery, and their deployments in the session's workspace."""

from sqlalchemy.orm import Session

from src.deploy.infrastructure import power_states
from src.deploy.infrastructure import repositories as crud_deploys
from src.opa_policies.infrastructure.decision_store import gate_version, record_gate_refusal
from src.shared.eventing import dispatcher as events
from src.shared.helpers.task_result import task_result


class CeleryTaskDesk:
    def __init__(self, db: Session) -> None:
        self._db = db

    def result(self, task_id: str):
        return task_result(task_id)

    def save_cost(self, task_id: str, cost: dict) -> None:
        crud_deploys.set_cost_by_task_id(db=self._db, task_id=task_id, cost=cost)

    def save_drift(self, task_id: str, drift: bool) -> None:
        crud_deploys.set_drift_by_task_id(db=self._db, task_id=task_id, drift=drift)

    def learn_power(self, task_id: str, result, command: str | None) -> None:
        try:  # the dispatcher tick retries it
            if power_states.learn(self._db, task_id, result.state, result.result) or not command:
                return
            found = crud_deploys.get_deploy_by_task_id(self._db, task_id)
            if found is not None:
                power_states.forget_after(self._db, found.id, command)
        except Exception:
            self._db.rollback()

    def save_gate_refusal(self, task_id: str, result) -> None:
        version = gate_version(result.args)
        record_gate_refusal(self._db, task_id, str(result.info), version, result.date_done)

    def announce_finish(self, task_id: str, state: str) -> None:
        """To the configured sinks (per-deploy webhook + global webhook/Kafka/Pub-Sub/
        EventBridge), deduped across polls."""
        try:
            # Gate on a cheap 60s-cached flag so this hot poll does NO eventing
            # work (no Redis, no extra query) when eventing is off (the default).
            if not (events.eventing_active(self._db) and events.dedup_first(f"{task_id}:{state}")):
                return
            dep = crud_deploys.get_deploy_by_task_id(self._db, task_id)
            if dep is None:
                return
            event = events.build_event(
                action=(dep.action or "").lower(),
                status="succeeded" if state == "SUCCESS" else "failed",
                deployment={
                    "id": dep.id,
                    "name": dep.name,
                    "squad": dep.squad,
                    "environment": dep.environment,
                    "stack_name": dep.stack_name,
                },
                task_id=task_id,
            )
            events.dispatch(self._db, event, extra_webhook_url=(dep.webhook_url or ""))
        except Exception:  # noqa: BLE001 — eventing must never break the status poll
            pass
