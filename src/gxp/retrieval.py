"""Search only passages visible to the caller on the occurrence date."""
import logging
import re
from collections import Counter
from datetime import date

import numpy as np

from gxp.audit import append_event


def allowed(db, user_id, as_of):
    sql = """SELECT c.chunk_id,c.version_id,d.doc_number,d.title,v.version_label,c.section_path,
                    v.effective_from,c.text
             FROM chunk c JOIN doc_version v USING(version_id) JOIN document d USING(doc_id)
             WHERE v.status IN ('effective','superseded','retired') AND v.effective_from<=?
             AND (v.effective_to IS NULL OR v.effective_to>?)
             AND EXISTS (SELECT 1 FROM doc_acl a JOIN user_role ur USING(role_id)
                         WHERE ur.user_id=? AND (a.doc_id=d.doc_id OR a.version_id=v.version_id))
             ORDER BY c.chunk_id"""
    cursor = db.execute(sql, (as_of.isoformat(), as_of.isoformat(), user_id))
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, row)) for row in cursor]


def lexical(db, query, texts, force_bm25=False):
    words = re.findall(r"\w+", query.lower())[:128]
    if not words or not texts:
        return []
    if not force_bm25 and db.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]:
        logging.info("Lexical search: SQLite FTS5")
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS temp.authorized_fts USING fts5(body)")
        db.execute("DELETE FROM temp.authorized_fts")
        db.executemany("INSERT INTO temp.authorized_fts(rowid,body) VALUES (?,?)", enumerate(texts, 1))
        expr = " OR ".join(f'"{word}"' for word in words)
        return [r[0]-1 for r in db.execute("SELECT rowid FROM temp.authorized_fts WHERE body MATCH ? "
                                           "ORDER BY rank,rowid", (expr,))]
    from rank_bm25 import BM25Okapi
    logging.info("Lexical search: BM25Okapi")
    tokens = [re.findall(r"\w+", text.lower()) for text in texts]
    scores = BM25Okapi(tokens).get_scores(words)
    matched = [i for i, doc in enumerate(tokens) if set(words).intersection(doc)]
    return sorted(matched, key=lambda i: -scores[i])


class LocalSearch:
    def __init__(self, embedder, reranker, embedder_id):
        from sentence_transformers import CrossEncoder, SentenceTransformer
        self.encoder = SentenceTransformer(str(embedder.resolve(strict=True)), device="cpu", local_files_only=True)
        self.reranker = CrossEncoder(str(reranker.resolve(strict=True)), device="cpu", local_files_only=True)
        self.embedder_id = embedder_id

    def encode(self, texts):
        return self.encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False).astype("float32")

    def dense(self, db, query, rows, texts):
        import faiss
        vectors = {}
        missing = []
        for i, row in enumerate(rows):
            saved = db.execute("SELECT vector FROM chunk_embedding WHERE chunk_id=? AND embedder_id=?",
                               (row["chunk_id"], self.embedder_id)).fetchone()
            if saved:
                vectors[i] = np.frombuffer(saved[0], dtype="float32")
            else:
                missing.append(i)
        if missing:
            for i, vector in zip(missing, self.encode([texts[i] for i in missing]), strict=True):
                vectors[i] = vector
                db.execute("INSERT OR IGNORE INTO chunk_embedding VALUES (?,?,?)",
                           (rows[i]["chunk_id"], self.embedder_id, vector.tobytes()))
        matrix = np.stack([vectors[i] for i in range(len(rows))])
        # This exact index physically contains only entitled, date-eligible vectors.
        index = faiss.IndexIDMap2(faiss.IndexFlatIP(matrix.shape[1]))
        index.add_with_ids(matrix, np.arange(len(rows), dtype="int64"))
        return index.search(self.encode([query]), min(20, len(rows)))[1][0].tolist()

    def scores(self, query, texts):
        return self.reranker.predict([(query, t) for t in texts], show_progress_bar=False).tolist()


def retrieve(db, user_id, as_of: date, query, search, provenance):
    rows = allowed(db, user_id, as_of)
    texts = [f"{r['title']} | {r['section_path']} | {r['text']}" for r in rows]
    fused = Counter()
    if rows:
        for ranking in (lexical(db, query, texts), search.dense(db, query, rows, texts)):
            for rank, i in enumerate(ranking[:20], 1):
                fused[i] += 1 / (60 + rank)
    candidates = [i for i, _ in fused.most_common(20)]
    scores = search.scores(query, [texts[i] for i in candidates]) if candidates else []
    ranked = sorted(zip(candidates, scores, strict=True), key=lambda item: -item[1])
    hits = [dict(rows[i], score=score) for i, score in ranked]
    append_event(db, actor=str(user_id), event_type="retrieval_executed", entity_type="search",
                 entity_id=as_of.isoformat(), payload=dict(provenance, as_of=as_of.isoformat(), query=query,
                 chunk_ids=[h["chunk_id"] for h in hits]))
    return hits
