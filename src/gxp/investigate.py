import json
import re
from datetime import UTC, datetime
from time import perf_counter

from pydantic import Field, ValidationError

from gxp.audit import append_event
from gxp.intake import Output, context, extract, triage
from gxp.retrieval import retrieve
from gxp.similar import historical


class Narrative(Output):
    sentences: list[str] = Field(min_length=1, max_length=4)


def citations(sentence, hits):
    """One factual sentence per element. Reject unrecognized or embedded bracket markup."""
    match = re.fullmatch(r"([^\[\]]+?)\s*((?:\[C[1-9]\d*\]\s*)+)[.!?]?", sentence.strip())
    if not match or re.search(r"[.!?](?:\s+|$)", match[1].strip().rstrip(".!?")):
        raise ValueError("Each sentence needs its own final source tag")
    ids = [int(n) for n in re.findall(r"\[C(\d+)\]", match[2])]
    if not set(ids) <= {h["chunk_id"] for h in hits}:
        raise ValueError("Citation points outside the supplied context")
    return ids


def evidence_gate(hits, thresholds):
    if not hits:
        return "no_effective_entitled_clause"
    if hits[0]["score"] < thresholds["min_top_score"]:
        return "low_top_score"
    if sum(h["score"] >= thresholds["min_chunk_score"] for h in hits) < thresholds["min_supporting_chunks"]:
        return "insufficient_support"
    return None


def grounded(generate, sentences, hits):
    feedback = ""
    for _ in range(2):
        try:
            result, trace = generate(feedback)
            claims = sentences(result)
            refs = [citations(claim, hits) for claim in claims]
            return result, trace, refs
        except (ValueError, ValidationError) as exc:
            feedback = str(exc)
    return None, None, []


def investigate(db, user, report, as_of, client, search, prompts, thresholds):
    start = perf_counter()
    deviation, fields = extract(db, client, prompts["extraction"], user, report)
    times = {"extraction":perf_counter()-start}
    query = fields.summary
    effective_date = as_of or fields.occurred_on
    start = perf_counter()
    hits = retrieve(db, user, effective_date, query, search, {
        "model_sha256":client.model["sha256"],"prompt_sha256":prompts["narrative"]["sha256"],
        "embedder_id":search.embedder_id}) if effective_date else []
    times["retrieval"] = perf_counter()-start
    evidence = {"query":query, "as_of":str(effective_date) if effective_date else None, "hits":hits,
                "sentences":[], "generations":{}, "latency":times}
    start = perf_counter()
    evidence["historical"] = historical(db, user, fields, effective_date, search)
    times["similar"] = perf_counter()-start
    reason = evidence_gate(hits, thresholds) if effective_date else "missing_occurrence_date"
    proposal = None
    refs = []
    context_hits = hits[:5]
    if not reason:
        start = perf_counter()
        proposal, trace, refs = grounded(
            lambda feedback: triage(client, prompts["triage"], {"text":report,"feedback":feedback}, context_hits),
            lambda result: [result.severity.rationale,result.impact.rationale,result.capa.rationale], context_hits)
        times["triage"] = perf_counter()-start
        if proposal:
            evidence["generations"]["triage"] = trace
        else:
            reason = "triage_citation_failure"
    if not reason:
        start = perf_counter()
        narrative, trace, narrative_refs = grounded(
            lambda feedback: client.generate(prompts["narrative"], {"passages":context(context_hits),
                                                                    "feedback":feedback}, Narrative),
            lambda result: result.sentences, context_hits)
        times["narrative"] = perf_counter()-start
        if narrative:
            evidence["sentences"] = narrative.sentences
            evidence["generations"]["narrative"] = trace
            refs.extend(narrative_refs)
        else:
            reason = "narrative_citation_failure"
    if reason:
        proposal = None
        refs = []
    evidence["reason"] = reason
    evidence["proposal"] = proposal.model_dump() if proposal else None
    status = "abstained" if reason else "under_review"
    prompt = prompts["narrative"]
    assessment = db.execute("""INSERT INTO assessment(deviation_id,proposed_severity,proposed_impact_category,
        capa_likely,confidence,rationale,evidence_json,model_id,model_sha256,prompt_id,prompt_sha256,
        generation_params_json,status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (deviation, proposal.severity.value if proposal else None, proposal.impact.value if proposal else None,
         proposal.capa.value if proposal else None, proposal.severity.confidence if proposal else None,
         proposal.severity.rationale if proposal else reason, json.dumps(evidence),client.model["id"],
         client.model["sha256"],prompt["id"],prompt["sha256"],json.dumps(client.params),status,
         datetime.now(UTC).isoformat())).lastrowid
    by_id = {h["chunk_id"]:h for h in hits}
    for i, ids in enumerate(refs):
        for chunk in ids:
            h = by_id[chunk]
            db.execute("""INSERT INTO citation(assessment_id,claim_index,chunk_id,version_id,section_path,verified)
                          VALUES (?,?,?,?,?,1)""", (assessment,i,chunk,h["version_id"],h["section_path"]))
    append_event(db,actor=str(user),event_type="abstention_raised" if reason else "draft_generated",
                 entity_type="assessment",entity_id=str(assessment),payload={"reason":reason,"as_of":evidence["as_of"],
                 "model_sha256":client.model["sha256"],"prompt_sha256":prompt["sha256"]})
    return assessment, fields, evidence
