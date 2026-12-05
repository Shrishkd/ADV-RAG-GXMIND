import hashlib
import json
from pathlib import Path

import pytest

from gxp.audit import verify_chain
from gxp.db.migrations import migrate
from gxp.db.session import session
from gxp.fixtures import HEADER, corpus_files, versions
from gxp.seed import seed, write_sources

DATA = Path(__file__).resolve().parents[1] / "data"


def test_generator_reproduces_published_sources(tmp_path):
    write_sources(tmp_path)
    write_sources(tmp_path)
    for relative, _ in corpus_files():
        assert (tmp_path / relative).read_bytes() == (DATA / relative).read_bytes()
    rows = [json.loads(line) for line in (tmp_path / "deviations/history.jsonl").read_text("utf-8").splitlines()]
    assert len({row["source_id"] for row in rows}) == 30
    assert all(row["header"] == HEADER and row["raw_text"].startswith(HEADER) for row in rows)
    assert len({v.number for v in versions()}) == 12
    assert all(v.markdown.startswith(HEADER) for v in versions())


def test_seed_windows_provenance_and_recurrences(tmp_path):
    path = tmp_path / "training.sqlite3"
    assert seed(DATA, path) == (18, 30)
    assert seed(DATA, path) == (0, 0)
    with session(path) as db:
        for v in versions():
            row = db.execute("""
                SELECT v.effective_from,v.effective_to,v.status,v.content_sha256,s.effective_from
                FROM doc_version v JOIN document d USING(doc_id)
                LEFT JOIN doc_version s ON s.version_id=v.superseded_by
                WHERE d.doc_number=? AND v.version_label=?""", (v.number, v.label)).fetchone()
            assert row == (v.start, v.end, "superseded" if v.end else "effective",
                           hashlib.sha256((DATA / v.path).read_bytes()).hexdigest(), v.end)
        assert db.execute("""SELECT count(*) FROM deviation WHERE equipment_id='PK-07'
                             AND occurred_on BETWEEN '2024-01-01' AND '2024-12-31'""").fetchone()[0] >= 3
        assert dict(db.execute("SELECT event_type,count(*) FROM audit_event GROUP BY event_type")) == {
            "document_ingested": 18, "version_superseded": 6, "deviation_created": 30,
        }
        assert verify_chain(db) is None


def test_changed_source_is_rejected_before_seeding(tmp_path):
    write_sources(tmp_path)
    first = next(versions())
    (tmp_path / first.path).write_text("edited", encoding="utf-8")
    path = tmp_path / "training.sqlite3"
    with pytest.raises(ValueError, match="Source"):
        seed(tmp_path, path)
    assert not path.exists()


def test_conflicting_identity_rolls_back_whole_seed(tmp_path):
    path = tmp_path / "training.sqlite3"
    migrate(path)
    with session(path) as db:
        db.execute("INSERT INTO app_user VALUES (-1,'existing','private')")
    with pytest.raises(ValueError, match="principal"):
        seed(DATA, path)
    with session(path) as db:
        for table in ("document", "doc_version", "audit_event", "deviation"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
