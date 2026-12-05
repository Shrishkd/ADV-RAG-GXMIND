"""Load the published fictional corpus and its provenance into SQLite."""

from datetime import UTC, datetime
from pathlib import Path

from gxp.audit import append_event, verify_chain
from gxp.db.migrations import migrate
from gxp.db.session import session
from gxp.fixtures import corpus_files, deviations, versions
from gxp.ingest import check_window, store_chunks

ACTOR = "synthetic-corpus-seeder"


def write_sources(root: Path) -> None:
    for relative, content in corpus_files():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if path.read_bytes() != content.encode("utf-8"):
                raise ValueError(f"Existing source differs: {path}")
        else:
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)


def _seed_versions(db):
    added = 0
    for v in versions():
        db.execute("""INSERT INTO document(doc_number,title,doc_type,owner_dept)
                      VALUES (?,?,'SOP',?) ON CONFLICT(doc_number) DO NOTHING""",
                   (v.number, v.topic.title, v.topic.dept))
        doc_id, title, kind, owner = db.execute(
            "SELECT doc_id,title,doc_type,owner_dept FROM document WHERE doc_number=?", (v.number,)
        ).fetchone()
        if (title, kind, owner) != (v.topic.title, "SOP", v.topic.dept):
            raise ValueError(f"Document identity conflict: {v.number}")
        existing = db.execute(
            "SELECT content_sha256,effective_from,version_id FROM doc_version WHERE doc_id=? AND version_label=?",
            (doc_id, v.label),
        ).fetchone()
        if existing:
            if existing[:2] != (v.digest, v.start):
                raise ValueError(f"Version conflict: {v.path}")
            store_chunks(db, existing[2], v.markdown)
            continue
        check_window(db, doc_id, v.start)
        previous = db.execute(
            "SELECT version_id,effective_from FROM doc_version WHERE doc_id=? AND status='effective'",
            (doc_id,),
        ).fetchall()
        if len(previous) > 1 or (previous and previous[0][1] >= v.start):
            raise ValueError(f"Conflicting effective windows: {v.number}")
        version_id = db.execute(
            """INSERT INTO doc_version(doc_id,version_label,status,effective_from,content_sha256)
               VALUES (?,?,'effective',?,?)""", (doc_id, v.label, v.start, v.digest)
        ).lastrowid
        store_chunks(db, version_id, v.markdown)
        append_event(db, actor=ACTOR, event_type="document_ingested", entity_type="doc_version",
                     entity_id=str(version_id), payload={"source": v.path.as_posix(), "sha256": v.digest,
                                                         "effective_from": v.start})
        if previous:
            old_id = previous[0][0]
            db.execute("""UPDATE doc_version SET status='superseded', effective_to=?, superseded_by=?
                          WHERE version_id=?""", (v.start, version_id, old_id))
            append_event(db, actor=ACTOR, event_type="version_superseded", entity_type="doc_version",
                         entity_id=str(old_id), payload={"successor": version_id, "effective_to": v.start})
        added += 1
    return added


def _seed_history(db):
    # Reserved negative identifiers separate fixture rows from application-assigned positive IDs.
    db.execute("INSERT INTO app_user(user_id,username,password_hash) VALUES (-1,?,'!') "
               "ON CONFLICT(user_id) DO NOTHING", (ACTOR,))
    if db.execute("SELECT username,password_hash FROM app_user WHERE user_id=-1").fetchone() != (ACTOR, "!"):
        raise ValueError("Fixture principal conflicts with an existing user")
    added = 0
    for i, row in enumerate(deviations(), 1):
        values = tuple(row[key] for key in
                       ("raw_text", "occurred_on", "reported_on", "batch_no", "equipment_id", "process_step", "area"))
        existing = db.execute("""SELECT raw_text,occurred_on,reported_on,batch_no,equipment_id,process_step,area,
                                        created_by FROM deviation WHERE deviation_id=?""", (-i,)).fetchone()
        if existing:
            if existing != (*values, -1):
                raise ValueError(f"Deviation conflict: {row['source_id']}")
            continue
        db.execute("""INSERT INTO deviation
                   (deviation_id,raw_text,occurred_on,reported_on,batch_no,equipment_id,process_step,area,
                    created_by,created_at) VALUES (?,?,?,?,?,?,?,?,-1,?)""",
                   (-i, *values, datetime.now(UTC).isoformat()))
        append_event(db, actor=ACTOR, event_type="deviation_created", entity_type="deviation",
                     entity_id=str(-i), payload={"source_id": row["source_id"], "occurred_on": row["occurred_on"]})
        added += 1
    return added


def seed(root: Path, database: Path) -> tuple[int, int]:
    for relative, expected in corpus_files():
        if (root / relative).read_bytes() != expected.encode("utf-8"):
            raise ValueError(f"Source does not match fixture definition: {relative}")
    migrate(database)
    with session(database) as db:
        db.execute("BEGIN IMMEDIATE")
        broken = verify_chain(db)
        if broken is not None:
            raise ValueError(f"Audit chain broken at event {broken}")
        return _seed_versions(db), _seed_history(db)
