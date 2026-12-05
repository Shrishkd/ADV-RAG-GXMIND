"""Schema-constrained intake and reviewer-facing proposals."""
import json
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from gxp.audit import append_event


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Extraction(Output):
    occurred_on: date | None
    reported_on: date | None
    product: str | None
    batch_no: str | None
    equipment_id: str | None
    process_step: str | None
    area: str | None
    summary: str
    confidence: float = Field(ge=0, le=1)


class Proposal(Output):
    rationale: str
    confidence: float = Field(ge=0, le=1)


class Severity(Proposal):
    value: Literal["minor", "major", "critical"]


class Impact(Proposal):
    value: Literal["documentation", "equipment", "process", "product"]


class Capa(Proposal):
    value: bool


class Triage(Output):
    severity: Severity
    impact: Impact
    capa: Capa


def extract(db, client, prompt, actor, report):
    if not report.strip() or len(report) > 12000:
        raise ValueError("A report must contain 1–12000 characters")
    result, trace = client.generate(prompt, {"report": report}, Extraction)
    fields = result.model_dump(mode="json")
    fields.update(raw=report, actor=actor, created=datetime.now(UTC).isoformat(),
                  extraction=json.dumps({"fields":result.model_dump(mode="json"), "generation":trace}))
    deviation = db.execute("""INSERT INTO deviation(raw_text,occurred_on,reported_on,product,batch_no,
        equipment_id,process_step,area,extraction_confidence,extraction_json,created_by,created_at)
        VALUES (:raw,:occurred_on,:reported_on,:product,:batch_no,:equipment_id,:process_step,:area,
        :confidence,:extraction,:actor,:created)""", fields).lastrowid
    append_event(db, actor=str(actor), event_type="deviation_created", entity_type="deviation",
                 entity_id=str(deviation), payload={"prompt_sha256":trace["prompt_sha256"],
                                                    "model_sha256":trace["model_sha256"]})
    return deviation, result


def context(hits):
    return {f"C{h['chunk_id']}": f"{h['doc_number']} v{h['version_label']} {h['section_path']} — {h['text']}"
            for h in hits}


def triage(client, prompt, report, hits):
    return client.generate(prompt, {"report":report,"passages":context(hits)}, Triage)
