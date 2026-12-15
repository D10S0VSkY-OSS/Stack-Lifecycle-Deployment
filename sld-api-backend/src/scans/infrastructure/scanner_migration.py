# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Bootstrap step p14_01: account scans are stored as `cloud`, not by the tool's name."""

from sqlalchemy import text
from sqlalchemy.engine import Connection


def rename_account_scanner(conn: Connection) -> None:
    conn.execute(text("UPDATE scan_results SET scanner = 'cloud' WHERE scanner = 'prowler'"))
