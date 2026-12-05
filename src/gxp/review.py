import argparse
import getpass
import hashlib
import hmac
import json
import secrets
from datetime import UTC, date, datetime

from gxp.audit import append_event
from gxp.config import load_settings
from gxp.db.session import session
from gxp.retrieval import allowed


def provision(db, username, password, role, documents):
    if len(password) < 12 or not username.strip() or role not in ("reviewer","investigator"):
        raise ValueError("Use a named account, valid role and a password of at least 12 characters")
    salt = secrets.token_bytes(16)
    hashed = hashlib.pbkdf2_hmac("sha256",password.encode(),salt,600000).hex()
    uid = db.execute("INSERT INTO app_user(username,password_hash) VALUES (?,?)",
                     (username,salt.hex()+"$"+hashed)).lastrowid
    db.execute("INSERT OR IGNORE INTO role(name) VALUES (?)",(role,))
    db.execute("INSERT INTO user_role SELECT ?,role_id FROM role WHERE name=?",(uid,role))
    # Document grants are account-specific, separate from workflow permissions.
    acl = db.execute("INSERT INTO role(name) VALUES (?)",("user:"+username,)).lastrowid
    db.execute("INSERT INTO user_role VALUES (?,?)",(uid,acl))
    for number in documents:
        row = db.execute("SELECT doc_id FROM document WHERE doc_number=?",(number,)).fetchone()
        if not row:
            raise ValueError(f"Unknown document: {number}")
        db.execute("INSERT INTO doc_acl(doc_id,role_id) VALUES (?,?)",(row[0],acl))
    append_event(db, actor="local-administrator",event_type="user_provisioned",entity_type="user",
                 entity_id=str(uid),payload={"role":role,"documents":documents})
    return uid


def authenticate(db, username, password):
    row = db.execute("SELECT user_id,password_hash FROM app_user WHERE username=?", (username,)).fetchone()
    if not row or "$" not in row[1]:
        raise PermissionError("Invalid credentials")
    salt, expected = row[1].split("$")
    actual = hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600000).hex()
    if not hmac.compare_digest(actual,expected):
        raise PermissionError("Invalid credentials")
    return row[0]


def reviewer(db, uid):
    return bool(db.execute("SELECT 1 FROM user_role JOIN role USING(role_id) WHERE user_id=? AND name='reviewer'",
                           (uid,)).fetchone())


def assessment_for(db, uid, assessment):
    row = db.execute("""SELECT a.status,a.evidence_json,d.created_by,a.model_sha256,a.prompt_sha256
        FROM assessment a JOIN deviation d USING(deviation_id) WHERE assessment_id=?""",(assessment,)).fetchone()
    if not row or (row[2] != uid and not reviewer(db,uid)):
        raise PermissionError("Assessment unavailable")
    data = json.loads(row[1])
    if data["hits"]:
        ids = {h["chunk_id"] for h in allowed(db, uid, date.fromisoformat(data["as_of"]))}
        if any(h["chunk_id"] not in ids for h in data["hits"]):
            raise PermissionError("Assessment unavailable")
    return row[0], data, row[3], row[4]


def sign(db, username, password, assessment, decision, meaning, comment="", edited=""):
    if decision not in ("accept","accept_with_edits","reject") or not meaning.strip():
        raise ValueError("Choose a decision and state the signature meaning")
    if decision == "accept_with_edits" and not edited.strip():
        raise ValueError("Edited text is required")
    uid = authenticate(db,username,password)
    if not reviewer(db,uid):
        raise PermissionError("Reviewer role required")
    status, _, model, prompt = assessment_for(db,uid,assessment)
    if status != "under_review":
        raise ValueError("Only pending assessments can be signed")
    signed = datetime.now(UTC).isoformat()
    db.execute("""INSERT INTO review(assessment_id,reviewer_user_id,decision,comment,edited_text,signed_at,
        signature_meaning) VALUES (?,?,?,?,?,?,?)""",(assessment,uid,decision,comment,edited,signed,meaning))
    changed = db.execute("UPDATE assessment SET status=? WHERE assessment_id=? AND status='under_review'",
                         ("rejected" if decision=="reject" else "accepted",assessment)).rowcount
    if changed != 1:
        raise ValueError("Assessment was already signed")
    append_event(db,actor=username,event_type="review_rejected" if decision=="reject" else "review_signed",
                 entity_type="assessment",entity_id=str(assessment),payload=dict(decision=decision,signed_at=signed,
                 meaning=meaning,model_sha256=model,prompt_sha256=prompt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("username")
    parser.add_argument("role",choices=["reviewer","investigator"])
    parser.add_argument("documents",nargs="*")
    args = parser.parse_args()
    with session(load_settings().database_path) as db:
        provision(db,args.username,getpass.getpass(),args.role,args.documents)
