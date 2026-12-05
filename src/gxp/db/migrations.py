import sqlite3
from pathlib import Path

from gxp.config import load_settings
from gxp.db.session import session

APPLICATION_ID = int.from_bytes(b"GxPA", "big")


def _apply(db, filename):
    # executescript() would commit the caller's transaction under Python 3.11.
    statement = ""
    for line in Path(__file__).with_name(filename).read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ""
    if statement.strip():
        raise ValueError("Incomplete migration statement")


def migrate(path: Path) -> None:
    with session(path) as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        application_id = db.execute("PRAGMA application_id").fetchone()[0]
        if application_id == APPLICATION_ID and version == 2:
            return
        if application_id == 0 and version == 0 and not db.execute(
                "SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
            _apply(db, "schema.sql")
            db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        elif (application_id, version) != (APPLICATION_ID, 1):
            raise ValueError("Expected an empty database or a supported GxP schema")
        _apply(db, "reviews_v2.sql")
        db.execute("PRAGMA user_version = 2")


if __name__ == "__main__":
    migrate(load_settings().database_path)
