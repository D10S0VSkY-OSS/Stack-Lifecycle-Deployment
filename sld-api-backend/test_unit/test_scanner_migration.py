from sqlalchemy import create_engine, text

from src.scans.infrastructure.scanner_migration import rename_account_scanner


def test_old_account_scans_take_the_new_name_and_code_scans_keep_theirs():
    with create_engine("sqlite://").begin() as conn:
        conn.execute(text("CREATE TABLE scan_results (id INTEGER, scanner TEXT)"))
        conn.execute(text("INSERT INTO scan_results VALUES (1,'prowler'),(2,'checkov')"))
        rename_account_scanner(conn)
        rows = conn.execute(text("SELECT scanner FROM scan_results ORDER BY id")).scalars().all()
    assert rows == ["cloud", "checkov"]
