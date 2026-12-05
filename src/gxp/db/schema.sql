CREATE TABLE document (
    doc_id INTEGER PRIMARY KEY,
    doc_number TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    doc_type TEXT NOT NULL,
    owner_dept TEXT NOT NULL
);
CREATE TABLE doc_version (
    version_id INTEGER PRIMARY KEY,
    doc_id INTEGER NOT NULL REFERENCES document,
    version_label TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('draft','effective','superseded','retired')),
    effective_from TEXT NOT NULL,
    effective_to TEXT CHECK(effective_to > effective_from),
    superseded_by INTEGER REFERENCES doc_version,
    content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
    UNIQUE(doc_id, version_label)
);
CREATE TABLE chunk (
    chunk_id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES doc_version,
    section_path TEXT NOT NULL,
    ordinal INTEGER NOT NULL CHECK(ordinal >= 0),
    text TEXT NOT NULL,
    token_count INTEGER NOT NULL CHECK(token_count >= 0),
    UNIQUE(version_id, ordinal),
    UNIQUE(chunk_id, version_id, section_path)
);
CREATE TABLE model_registry (
    model_id TEXT PRIMARY KEY NOT NULL,
    path TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK(length(sha256) = 64),
    licence TEXT NOT NULL,
    UNIQUE(model_id, sha256)
);
CREATE TABLE prompt_registry (
    prompt_id TEXT PRIMARY KEY NOT NULL,
    path TEXT NOT NULL,
    sha256 TEXT NOT NULL CHECK(length(sha256) = 64),
    UNIQUE(prompt_id, sha256)
);
CREATE TABLE chunk_embedding (
    chunk_id INTEGER NOT NULL REFERENCES chunk,
    embedder_id TEXT NOT NULL REFERENCES model_registry,
    vector BLOB NOT NULL,
    PRIMARY KEY(chunk_id, embedder_id)
);
CREATE TABLE app_user (
    user_id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE role (
    role_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE user_role (
    user_id INTEGER NOT NULL REFERENCES app_user,
    role_id INTEGER NOT NULL REFERENCES role,
    PRIMARY KEY(user_id, role_id)
);
CREATE TABLE doc_acl (
    doc_id INTEGER REFERENCES document,
    version_id INTEGER REFERENCES doc_version,
    role_id INTEGER NOT NULL REFERENCES role,
    CHECK((doc_id IS NULL) <> (version_id IS NULL)),
    UNIQUE(doc_id, role_id),
    UNIQUE(version_id, role_id)
);
CREATE TABLE deviation (
    deviation_id INTEGER PRIMARY KEY,
    raw_text TEXT NOT NULL,
    occurred_on TEXT,
    reported_on TEXT,
    product TEXT,
    batch_no TEXT,
    equipment_id TEXT,
    process_step TEXT,
    area TEXT,
    extraction_json TEXT CHECK(json_valid(extraction_json)),
    extraction_confidence REAL CHECK(extraction_confidence BETWEEN 0 AND 1),
    created_by INTEGER NOT NULL REFERENCES app_user,
    created_at TEXT NOT NULL
);
CREATE TABLE assessment (
    assessment_id INTEGER PRIMARY KEY,
    deviation_id INTEGER NOT NULL REFERENCES deviation,
    proposed_severity TEXT,
    proposed_impact_category TEXT,
    capa_likely INTEGER CHECK(capa_likely IN (0,1)),
    confidence REAL CHECK(confidence BETWEEN 0 AND 1),
    rationale TEXT,
    evidence_json TEXT NOT NULL CHECK(json_valid(evidence_json)),
    model_id TEXT NOT NULL,
    model_sha256 TEXT NOT NULL,
    prompt_id TEXT NOT NULL,
    prompt_sha256 TEXT NOT NULL,
    generation_params_json TEXT NOT NULL CHECK(json_valid(generation_params_json)),
    status TEXT NOT NULL CHECK(status IN ('draft','under_review','accepted','rejected','abstained')),
    created_at TEXT NOT NULL,
    FOREIGN KEY(model_id, model_sha256) REFERENCES model_registry(model_id, sha256),
    FOREIGN KEY(prompt_id, prompt_sha256) REFERENCES prompt_registry(prompt_id, sha256)
);
CREATE TABLE citation (
    citation_id INTEGER PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessment,
    claim_index INTEGER NOT NULL CHECK(claim_index >= 0),
    chunk_id INTEGER NOT NULL,
    version_id INTEGER NOT NULL,
    section_path TEXT NOT NULL,
    verified INTEGER NOT NULL CHECK(verified IN (0,1)),
    FOREIGN KEY(chunk_id, version_id, section_path) REFERENCES chunk(chunk_id, version_id, section_path)
);
CREATE TABLE review (
    review_id INTEGER PRIMARY KEY,
    assessment_id INTEGER NOT NULL REFERENCES assessment,
    reviewer_user_id INTEGER NOT NULL REFERENCES app_user,
    decision TEXT NOT NULL CHECK(decision IN ('accept','accept_with_edits','reject')),
    comment TEXT,
    edited_text TEXT,
    signed_at TEXT NOT NULL,
    signature_meaning TEXT NOT NULL CHECK(length(trim(signature_meaning)) > 0)
);
CREATE TRIGGER assessment_starts_unapproved BEFORE INSERT ON assessment
WHEN NEW.status = 'accepted'
BEGIN
    SELECT RAISE(ABORT, 'New assessments cannot be accepted');
END;
CREATE TRIGGER assessment_accept_requires_review BEFORE UPDATE OF status ON assessment
WHEN NEW.status = 'accepted' AND NOT EXISTS (
    SELECT 1 FROM review WHERE assessment_id = OLD.assessment_id
    AND decision IN ('accept','accept_with_edits')
)
BEGIN
    SELECT RAISE(ABORT, 'Signed acceptance required');
END;
CREATE TABLE audit_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    actor TEXT NOT NULL,
    event_type TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    payload_json TEXT NOT NULL CHECK(json_valid(payload_json)),
    prev_hash TEXT NOT NULL CHECK(length(prev_hash) = 64),
    row_hash TEXT NOT NULL CHECK(length(row_hash) = 64)
);
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_event
BEGIN
    SELECT RAISE(ABORT, 'Audit events are append-only');
END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_event
BEGIN
    SELECT RAISE(ABORT, 'Audit events are append-only');
END;
CREATE TRIGGER audit_no_replace BEFORE INSERT ON audit_event
WHEN EXISTS (SELECT 1 FROM audit_event WHERE seq = NEW.seq)
BEGIN
    SELECT RAISE(ABORT, 'Audit events are append-only');
END;
