"""Load the published fictional corpus and its provenance into SQLite."""

from datetime import UTC, datetime
from pathlib import Path

from gxp.audit import append_event, verify_chain
from gxp.db.migrations import migrate
from gxp.db.session import session
from gxp.fixtures import corpus_files, deviations, versions
from gxp.ingest import load_version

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
    return sum(load_version(db, number=v.number, label=v.label, title_in=v.topic.title,
                            owner_in=v.topic.dept, start=v.start, markdown=v.markdown,
                            source=v.path.as_posix(), actor=ACTOR) for v in versions())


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
