import sqlite3
from pathlib import Path

from gxp.config import load_settings
from gxp.db.session import session

APPLICATION_ID = int.from_bytes(b"GxPA", "big")


def migrate(path: Path) -> None:
    schema = Path(__file__).with_name("schema.sql")
    with session(path) as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        application_id = db.execute("PRAGMA application_id").fetchone()[0]
        if application_id == APPLICATION_ID and version == 1:
            return
        if application_id or version != 0 or db.execute(
            "SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1"
        ).fetchone():
            raise ValueError("Expected an empty database or a supported GxP schema")
        # executescript() implicitly commits an open transaction in Python 3.11.
        statement = ""
        for line in schema.read_text(encoding="utf-8").splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement = ""
        if statement.strip():
            raise ValueError("Incomplete migration statement")
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute("PRAGMA user_version = 1")


if __name__ == "__main__":
    migrate(load_settings().database_path)
