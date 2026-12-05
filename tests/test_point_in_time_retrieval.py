from datetime import date
from pathlib import Path

from gxp.db.session import session
from gxp.seed import seed
from gxp.retrieval import allowed, lexical


def test_date_and_acl_before_search(tmp_path):
    path = tmp_path / "demo.sqlite3"
    seed(Path("data"), path)
    with session(path) as db:
        db.execute("INSERT INTO role VALUES (1,'fixture viewer')")
        db.execute("INSERT INTO user_role VALUES (-1,1)")
        db.execute("INSERT INTO doc_acl(doc_id,role_id) SELECT doc_id,1 FROM document WHERE doc_number='SOP-QA-004'")
        for day, window in [("2025-03-31","24 hours"), ("2025-04-01","12 hours"), ("2026-02-01","8 hours")]:
            rows = allowed(db, -1, date.fromisoformat(day))
            assert {r["doc_number"] for r in rows} == {"SOP-QA-004"}
            assert window in next(r["text"] for r in rows if r["section_path"].startswith("5.2"))
        assert not allowed(db, 99, date.today())
        for fallback in (True, False):
            assert lexical(db, "notify", ["notify quality", "independent witness"], fallback) == [0]
