# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Step p6_01: names unique per workspace instead of across the platform.

Old constraints are found by their columns, not their names: installs made by
different releases (and engines) named them differently. Postgres only; SQLite
(unit tests) gets the new ones from create_all.
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

# table -> (old unique columns, new constraint name, new unique columns)
UNIQUES = {
    "stacks": (["stack_name"], "uq_stack_name", ["workspace_id", "stack_name"]),
    "deployments": (
        ["squad", "environment", "name", "stack_name"],
        "uq_deploy_name",
        ["workspace_id", "squad", "environment", "name", "stack_name"],
    ),
    "integrations": (["name"], "uq_integration_name", ["workspace_id", "name"]),
    "workflows": (["name"], "uq_workflow_name", ["workspace_id", "name"]),
}
DEPLOY_STACK_FK = (
    "ALTER TABLE deployments ADD CONSTRAINT fk_deploy_stack FOREIGN KEY"
    " (workspace_id, stack_name) REFERENCES stacks (workspace_id, stack_name)"
)


def _drop_old_fk(conn: Connection) -> None:
    """deployments.stack_name -> stacks.stack_name alone pins the global unique."""
    for fk in inspect(conn).get_foreign_keys("deployments"):
        if fk["referred_table"] == "stacks" and fk["constrained_columns"] == ["stack_name"]:
            conn.execute(text(f'ALTER TABLE deployments DROP CONSTRAINT "{fk["name"]}"'))


def _drop_old_unique(conn: Connection, table: str, columns: list[str]) -> None:
    inspector = inspect(conn)
    for unique in inspector.get_unique_constraints(table):
        if sorted(unique["column_names"]) == sorted(columns):
            conn.execute(text(f'ALTER TABLE {table} DROP CONSTRAINT "{unique["name"]}"'))
    for index in inspector.get_indexes(table):
        if index["unique"] and sorted(index["column_names"]) == sorted(columns):
            conn.execute(text(f'DROP INDEX "{index["name"]}"'))


def _add_unique(conn: Connection, table: str, name: str, columns: list[str]) -> None:
    found = {u["name"] for u in inspect(conn).get_unique_constraints(table)}
    if name not in found:
        conn.execute(
            text(f"ALTER TABLE {table} ADD CONSTRAINT {name} UNIQUE ({', '.join(columns)})")
        )


def swap_uniques(conn: Connection) -> None:
    if conn.dialect.name != "postgresql":
        return
    _drop_old_fk(conn)
    for table, (old, name, new) in UNIQUES.items():
        _drop_old_unique(conn, table, old)
        _add_unique(conn, table, name, new)
    names = {fk["name"] for fk in inspect(conn).get_foreign_keys("deployments")}
    if "fk_deploy_stack" not in names:
        conn.execute(text(DEPLOY_STACK_FK))


# Step p8_03: budgets were unique per squad across the platform.
BUDGET_UNIQUE = (["squad"], "uq_budget_squad", ["workspace_id", "squad"])


def swap_budget_unique(conn: Connection) -> None:
    if conn.dialect.name != "postgresql":
        return
    old, name, new = BUDGET_UNIQUE
    _drop_old_unique(conn, "budgets", old)
    _add_unique(conn, "budgets", name, new)
