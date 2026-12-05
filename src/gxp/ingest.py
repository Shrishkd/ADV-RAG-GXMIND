"""Build citation-sized passages within numbered SOP headings."""
import re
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
