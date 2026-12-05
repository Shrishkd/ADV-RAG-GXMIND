import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from gxp.audit import append_event, verify_chain
from gxp.db.migrations import migrate
from gxp.db.session import session


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "audit.sqlite3"
    migrate(path)
    return path


def record(db, entity_id="test"):
    return append_event(db, actor="operator", event_type="deviation_created",
                        entity_type="deviation", entity_id=entity_id, payload={"z": 1, "a": "°"})


def test_digest_and_genesis(path):
    with session(path) as db:
        assert verify_chain(db) is None
        assert record(db) == 1
        db.row_factory = sqlite3.Row
        row = dict(db.execute("SELECT * FROM audit_event").fetchone())
        assert row.pop("prev_hash") == "0" * 64
        digest = row.pop("row_hash")
        assert row["payload_json"] == '{"a":"°","z":1}'
        assert datetime.fromisoformat(row["ts_utc"]).utcoffset() == timedelta(0)
        canonical = json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        assert digest == hashlib.sha256((canonical + "0" * 64).encode()).hexdigest()
        assert verify_chain(db) is None


@pytest.mark.parametrize("statement", [
    "UPDATE audit_event SET actor='new' WHERE seq=1",
    "DELETE FROM audit_event WHERE seq=1",
    "INSERT OR REPLACE INTO audit_event SELECT * FROM audit_event WHERE seq=1",
])
def test_direct_sql_cannot_rewrite(path, statement):
    with session(path) as db:
        record(db)
    with sqlite3.connect(path) as console:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            console.execute(statement)


@pytest.mark.parametrize(("trigger", "mutation", "broken"), [
    ("audit_no_update", "UPDATE audit_event SET actor='changed' WHERE seq=2", 2),
    ("audit_no_update", "UPDATE audit_event SET actor=x'ff' WHERE seq=2", 2),
    ("audit_no_update", "UPDATE audit_event SET prev_hash=hex(zeroblob(32)) WHERE seq=2", 2),
    ("audit_no_delete", "DELETE FROM audit_event WHERE seq=2", 2),
    ("audit_no_delete", "DELETE FROM audit_event WHERE seq=3", 3),
])
def test_reports_first_damage_after_privileged_tampering(path, trigger, mutation, broken):
    with session(path) as db:
        for _ in range(3):
            record(db)
        db.execute(f"DROP TRIGGER {trigger}")
        db.execute(mutation)
        assert verify_chain(db) == broken


def test_business_change_and_event_roll_back_together(path):
    with pytest.raises(RuntimeError):
        with session(path) as db:
            db.execute("INSERT INTO role(name) VALUES ('test')")
            record(db)
            raise RuntimeError("abort")
    with session(path) as db:
        assert db.execute("SELECT count(*) FROM role").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM audit_event").fetchone()[0] == 0
        assert record(db) == 1


def test_concurrent_writers_share_one_chain(path):
    def writer(i):
        with session(path) as db:
            return record(db, str(i))
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(writer, range(24))) == list(range(1, 25))
    with session(path) as db:
        assert verify_chain(db) is None
