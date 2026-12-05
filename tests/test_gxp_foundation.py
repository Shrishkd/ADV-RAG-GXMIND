import os
import sqlite3

import pytest

from gxp.config import load_settings
from gxp.db.migrations import migrate
from gxp.db.session import session


def test_migration_is_repeatable(tmp_path):
    path = tmp_path / "store" / "gxp.sqlite3"
    migrate(path)
    with session(path) as db:
        db.execute("INSERT INTO role(name) VALUES ('investigator')")
    migrate(path)
    with session(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert db.execute("SELECT name FROM role").fetchone() == ("investigator",)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO user_role VALUES (99, 99)")


@pytest.mark.parametrize("version", [0, 1, 2])
def test_foreign_database_is_preserved(tmp_path, version):
    path = tmp_path / "other.sqlite3"
    with session(path) as db:
        db.execute("CREATE TABLE existing (id INTEGER)")
        db.execute(f"PRAGMA user_version = {version}")
    with pytest.raises(ValueError):
        migrate(path)
    with session(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (version,)
        assert db.execute("SELECT name FROM sqlite_schema").fetchall() == [("existing",)]


def test_settings_enforce_offline_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GXP_SEED", raising=False)
    monkeypatch.setenv("HF_HUB_OFFLINE", "0")
    (tmp_path / ".env").write_text("GXP_SEED=17\n", encoding="utf-8")
    assert load_settings().seed == 17
    assert os.environ["HF_HUB_OFFLINE"] == "1"
