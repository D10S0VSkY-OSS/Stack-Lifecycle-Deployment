# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap step p8_05: the stack's icon key (create_all made it on a fresh database)."""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Connection


def add_icon_column(conn: Connection) -> None:
    if "icon" not in {c["name"] for c in inspect(conn).get_columns("stacks")}:
        conn.execute(text("ALTER TABLE stacks ADD COLUMN icon VARCHAR(40)"))
