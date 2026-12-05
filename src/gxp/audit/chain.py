import hashlib
import json
import sqlite3
from datetime import UTC, datetime

GENESIS = "0" * 64
FIELDS = ("seq", "ts_utc", "actor", "event_type", "entity_type", "entity_id", "payload_json")


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _digest(event: dict, previous: str) -> str:
    return hashlib.sha256((_canonical(event) + previous).encode("utf-8")).hexdigest()


def append_event(db: sqlite3.Connection, *, actor: str, event_type: str,
                 entity_type: str, entity_id: str, payload: dict) -> int:
    """Acquire the writer lock before reading the tip. The caller owns the commit."""
    if not all(isinstance(s, str) and s.strip() for s in (actor, event_type, entity_type, entity_id)):
        raise ValueError("Audit identity and event fields must contain text")
    payload_json = _canonical(payload)
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")
    else:
        # Promote an existing deferred transaction before reading the tip.
        db.execute("UPDATE audit_event SET seq = seq WHERE 0")
    tip = db.execute("SELECT seq, row_hash FROM audit_event ORDER BY seq DESC LIMIT 1").fetchone()
    seq, previous = (tip[0] + 1, tip[1]) if tip else (1, GENESIS)
    event = dict(seq=seq, ts_utc=datetime.now(UTC).isoformat(), actor=actor,
                 event_type=event_type, entity_type=entity_type, entity_id=entity_id,
                 payload_json=payload_json)
    db.execute(
        """INSERT INTO audit_event
           (seq, ts_utc, actor, event_type, entity_type, entity_id, payload_json, prev_hash, row_hash)
           VALUES (:seq,:ts_utc,:actor,:event_type,:entity_type,:entity_id,:payload_json,:prev,:digest)""",
        {**event, "prev": previous, "digest": _digest(event, previous)},
    )
    return seq


def verify_chain(db: sqlite3.Connection) -> int | None:
    """Return the first broken sequence number, or None for an intact snapshot."""
    previous = GENESIS
    expected = 1
    # Read the sequence high-water mark and all rows in one SQLite snapshot.
    rows = db.execute("""
        SELECT tip.last_seq, a.seq, a.ts_utc, a.actor, a.event_type, a.entity_type,
               a.entity_id, a.payload_json, a.prev_hash, a.row_hash
        FROM (SELECT coalesce(max(seq), 0) AS last_seq FROM sqlite_sequence
              WHERE name = 'audit_event') AS tip
        LEFT JOIN audit_event AS a ON 1 ORDER BY a.seq
    """)
    for row in rows:
        last_seq = row[0]
        seq = row[1]
        if seq is None:
            break
        if seq != expected or row[-2] != previous:
            return expected
        event = dict(zip(FIELDS, row[1:-2], strict=True))
        try:
            digest = _digest(event, previous)
        except (TypeError, ValueError):
            return seq
        if row[-1] != digest:
            return seq
        previous = row[-1]
        expected += 1
    return expected if expected <= last_seq else None
