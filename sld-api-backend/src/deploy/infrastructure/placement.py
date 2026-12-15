# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Where a v2 deployment goes: project and environment ids, and the v1 strings for them.

Deployments still store squad and environment strings, and the session maps those to
ids on write (v1_scope). A place is accepted only if that mapping lands on the very
project and environment named, so a v2 id never silently turns into another row.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from src.shared_kernel.domain.errors import NotFoundError, ValidationFailedError
from src.tenancy.infrastructure import legacy_rows
from src.tenancy.infrastructure.sql_projects import SqlEnvironments, SqlProjects


@dataclass(frozen=True)
class Place:
    project_id: object
    environment_id: object
    squad: str
    environment: str


def _project(db: Session, workspace_id, ref: str):
    row = SqlProjects(db, workspace_id).find(ref)
    if row is None:
        raise NotFoundError("no such project")
    return row


def _environment(db: Session, workspace_id, ref: str, project_id):
    row = SqlEnvironments(db, workspace_id).find(ref)
    if row is None or row.project_id not in (None, project_id):
        raise NotFoundError("no such environment in that project")
    return row


def resolve_place(db: Session, workspace_id, project_ref: str, environment_ref: str) -> Place:
    project = _project(db, workspace_id, project_ref)
    environment = _environment(db, workspace_id, environment_ref, project.id)
    squad = project.legacy_squad or project.slug
    if environment.legacy_name is None and environment.project_id is not None:
        # A project's own environment gets a v1 name unique in the workspace.
        environment.legacy_name = f"{project.slug}-{environment.slug}"[:200]
        db.flush()
    name = environment.legacy_name or environment.slug
    conn = db.connection()
    mapped = (
        legacy_rows.ensure_project(conn, workspace_id, squad),
        legacy_rows.ensure_environment(conn, workspace_id, name),
    )
    if mapped != (project.id, environment.id):
        db.rollback()
        raise ValidationFailedError(
            "this environment cannot hold deployments yet: its name is taken by another one",
            "ENVIRONMENT_NOT_DEPLOYABLE",
        )
    return Place(project.id, environment.id, squad, name)


def resolve_project(db: Session, workspace_id, ref: str) -> tuple:
    """(project id, its v1 squad) for a v2 project ref; the squad maps back to it."""
    project = _project(db, workspace_id, ref)
    squad = project.legacy_squad or project.slug
    if legacy_rows.ensure_project(db.connection(), workspace_id, squad) != project.id:
        db.rollback()
        raise ValidationFailedError(
            "this project cannot hold rows yet: its name is taken", "PROJECT_NOT_MAPPABLE"
        )
    return project.id, squad
