"""Build citation-sized passages within numbered SOP headings."""
import hashlib
import re
from gxp.audit import append_event
from datetime import date


def chunks(markdown, budget=400, overlap=60):
    if not 0 <= overlap < budget:
        raise ValueError("Overlap must be smaller than the token budget")
    headings = list(re.finditer(r"^#{2,6}\s+([^\n]+)$", markdown, re.MULTILINE))
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(markdown)
        body = markdown[heading.end():end].strip()
        tokens = list(re.finditer(r"\w+|[^\w\s]", body))
        start = 0
        while start < len(tokens):
            stop = min(start + budget, len(tokens))
            yield heading[1].strip(), body[tokens[start].start():tokens[stop-1].end()], stop - start
            if stop == len(tokens):
                break
            start = stop - overlap


def store_chunks(db, version_id, markdown):
    rows = [(version_id, section, i, text, count)
            for i, (section, text, count) in enumerate(chunks(markdown))]
    if not rows:
        raise ValueError("A procedure needs at least one nonempty section")
    existing = db.execute("SELECT version_id,section_path,ordinal,text,token_count FROM chunk "
                          "WHERE version_id=? ORDER BY ordinal", (version_id,)).fetchall()
    if existing and existing != rows:
        raise ValueError("Stored chunks differ from version content")
    if not existing:
        db.executemany("INSERT INTO chunk(version_id,section_path,ordinal,text,token_count) VALUES (?,?,?,?,?)", rows)


def check_window(db, doc_id, start):
    if date.fromisoformat(start).isoformat() != start:
        raise ValueError("Expected ISO calendar date")
    if db.execute("""SELECT 1 FROM doc_version WHERE doc_id=? AND status!='draft'
                     AND (effective_from>=? OR effective_to>?
                     OR (effective_to IS NULL AND status!='effective'))""", (doc_id,start,start)).fetchone():
        raise ValueError("Revision would overlap a published window")


def load_version(db, *, number, label, title_in, owner_in, start, markdown, source, actor):
    """Import a new published revision within the caller's write transaction."""
    checksum = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    db.execute("""INSERT INTO document(doc_number,title,doc_type,owner_dept)
                  VALUES (?,?,'SOP',?) ON CONFLICT(doc_number) DO NOTHING""",
               (number, title_in, owner_in))
    doc_id, title, kind, owner = db.execute(
        "SELECT doc_id,title,doc_type,owner_dept FROM document WHERE doc_number=?", (number,)
    ).fetchone()
    if (title, kind, owner) != (title_in, "SOP", owner_in):
        raise ValueError(f"Document identity conflict: {number}")
    existing = db.execute(
        "SELECT content_sha256,effective_from,version_id FROM doc_version WHERE doc_id=? AND version_label=?",
        (doc_id, label),
    ).fetchone()
    if existing:
        if existing[:2] != (checksum, start):
            raise ValueError(f"Version conflict: {source}")
        store_chunks(db, existing[2], markdown)
        return False
    check_window(db, doc_id, start)
    previous = db.execute(
        "SELECT version_id,effective_from FROM doc_version WHERE doc_id=? AND status='effective'",
        (doc_id,),
    ).fetchall()
    if len(previous) > 1 or (previous and previous[0][1] >= start):
        raise ValueError(f"Conflicting effective windows: {number}")
    version_id = db.execute(
        """INSERT INTO doc_version(doc_id,version_label,status,effective_from,content_sha256)
           VALUES (?,?,'effective',?,?)""", (doc_id, label, start, checksum)
    ).lastrowid
    store_chunks(db, version_id, markdown)
    append_event(db, actor=actor, event_type="document_ingested", entity_type="doc_version",
                 entity_id=str(version_id), payload={"source": source, "sha256": checksum,
                                                     "effective_from": start})
    if previous:
        old_id = previous[0][0]
        db.execute("""UPDATE doc_version SET status='superseded', effective_to=?, superseded_by=?
                      WHERE version_id=?""", (start, version_id, old_id))
        append_event(db, actor=actor, event_type="version_superseded", entity_type="doc_version",
                     entity_id=str(old_id), payload={"successor": version_id, "effective_to": start})
    return True
