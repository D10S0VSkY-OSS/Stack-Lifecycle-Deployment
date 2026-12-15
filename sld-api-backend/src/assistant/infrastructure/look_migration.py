# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap step p12_01: the companion's finish and accessory on existing look rows.

`create_all` never alters a table that already exists; the defaults keep every saved
look as it was (flat, no accessory).
"""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection

COLUMNS = {
    "finish": "VARCHAR(10) NOT NULL DEFAULT 'flat'",
    "accessory": "VARCHAR(12) NOT NULL DEFAULT 'none'",
}


def add_look_wear_columns(conn: Connection) -> None:
    present = {c["name"] for c in inspect(conn).get_columns("assistant_looks")}
    for name, ddl in COLUMNS.items():
        if name not in present:
            conn.execute(text(f"ALTER TABLE assistant_looks ADD COLUMN {name} {ddl}"))
