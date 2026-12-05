"""Source material for the fictional training site. All identifiers are synthetic."""

from dataclasses import dataclass
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path

HEADER = "SYNTHETIC TRAINING DATA — NOT A REAL GMP RECORD"


@dataclass(frozen=True)
class Topic:
    title: str
    dept: str
    equipment: str
    field: str
    actions: tuple[str, ...]
    observation: str
    second_observation: str


TOPICS = (
    Topic("Line clearance", "Packaging", "PK-07", "clearance checklist",
          ("Record the previous batch label count on the clearance checklist.",
           "Record the previous batch label count and obtain an independent countersignature."),
          "A previous lot label was still in the carton guide.", "The label count box was blank."),
    Topic("Equipment cleaning", "Production", "MX-12", "cleaning log",
          ("Enter the cleaning completion time in the equipment log.",
           "Enter the completion time and attach the signed cleaning checklist."),
          "The cleaning log had a start time only.", "The checklist referenced the adjacent mixer."),
    Topic("Environmental monitoring", "Facilities", "EM-03", "location map",
          ("Compare each recorded location with the sampling map.",
           "Compare each recorded location with the map and record its revision number."),
          "Two entries used the same location code.", "The map revision was missing from the worksheet."),
    Topic("Deviation management", "Quality", "QS-04", "intake form",
          ("Notify the quality desk within 24 hours of discovery.",
           "Notify the quality desk within 12 hours of discovery.",
           "Notify the quality desk within 8 hours of discovery."),
          "The discovery timestamp preceded notification by 15 hours.", "The intake email omitted the area."),
    Topic("Corrective and preventive action", "Quality", "QS-05", "CAPA tracker",
          ("Name the action owner before routing the proposal.",
           "Name the action owner and an independent effectiveness reviewer before routing the proposal."),
          "The action owner field still read unassigned.", "The effectiveness check had no reviewer."),
    Topic("Batch record review", "Quality", "BR-02", "batch record index",
          ("Reconcile the attachment list against the batch record index.",),
          "Attachment four was missing from the folder.", "Two pages carried the same attachment number."),
    Topic("Temperature excursion handling", "Warehouse", "TC-09", "logger export",
          ("Preserve the original logger export and identify the affected storage interval.",),
          "The export had a gap between two evening readings.", "The alarm printout lacked a logger identifier."),
    Topic("Balance calibration", "Metrology", "BL-14", "calibration register",
          ("Match the balance serial number to its calibration register entry before use.",),
          "The asset label and register showed different serial numbers.", "The calibration label was unreadable."),
    Topic("Gowning", "Operations", "EN-02", "entry checklist",
          ("Record the observed gowning check on the entry checklist.",),
          "The observer box was empty on the entry sheet.", "The entry sheet listed the wrong room."),
    Topic("OOS investigation", "Laboratory", "LB-08", "laboratory worksheet",
          ("Preserve the original analytical worksheet and route the discrepancy to the laboratory lead.",),
          "A reported result differed from its source worksheet.", "The analyst could not locate the original calculation."),
    Topic("Change control", "Engineering", "CC-11", "change register",
          ("Link the proposed equipment change to its impact assessment before scheduling work.",),
          "The work order referenced an unsigned impact assessment.", "The change number on the drawing was illegible."),
    Topic("Training qualification", "Training", "TR-10", "training matrix",
          ("Match the assigned procedure revision to the training matrix before assigning independent work.",),
          "The training matrix listed the prior procedure revision.", "A shift assignment had no matching qualification entry."),
)


@dataclass(frozen=True)
class Version:
    number: str
    label: str
    topic: Topic
    start: str
    end: str | None
    markdown: str

    @property
    def path(self):
        return Path("sop") / f"{self.number}-v{self.label}.md"

    @property
    def digest(self):
        return hashlib.sha256(self.markdown.encode("utf-8")).hexdigest()


def versions():
    dates = ("2024-01-01", "2025-04-01", "2026-02-01")
    for index, topic in enumerate(TOPICS, 1):
        number = f"SOP-QA-{index:03}"
        for revision, action in enumerate(topic.actions):
            label = f"{revision + 1:02}"
            end = dates[revision + 1] if revision + 1 < len(topic.actions) else None
            history = "Initial training issue." if not revision else f"Revised section 5.2. Supersedes v{revision:02}."
            markdown = f"""{HEADER}

# {number} v{label} — {topic.title}

Owner: {topic.dept}
Effective from: {dates[revision]}
Effective until (exclusive): {end or 'open'}

## 1 Purpose
Describe the evidence required for {topic.title.lower()} at the fictional training site.

## 2 Scope
Applies to the {topic.dept.lower()} team and its {topic.field}.

## 3 Responsibilities
The operator completes the {topic.field}. The shift lead reconciles discrepancies with Quality.

## 4 Definitions
The source record for this procedure is the {topic.field} identified by date and area.

## 5 Procedure
### 5.1 Identify the source
Enter the batch or work order identifier on the {topic.field}.
### 5.2 Required check
{action}
### 5.3 Handover
Record the check outcome and the responsible operator before handover.

## 6 Deviation Handling
Preserve the original {topic.field} and send the observed discrepancy to the quality desk.

## 7 References
Fictional site deviation intake form QF-004 and the {topic.field}.

## 8 Revision History
v{label}, effective {dates[revision]}. {history}
"""
            yield Version(number, label, topic, dates[revision], end, markdown)


def deviations():
    for i in range(30):
        # Extra packaging incidents create a rolling-year recurrence.
        topic = TOPICS[0] if i in (4, 8, 16, 20) else TOPICS[i % len(TOPICS)]
        found = date(2024, 1, 15) + timedelta(days=35 * i)
        batch = f"SIM-{found.year}-{i + 1:03}"
        incident = topic.observation if i < 12 else topic.second_observation
        lead = (f"Shift handover, {found}: {topic.equipment}, batch {batch}.",
                f"{topic.equipment} / {batch}. Date on sheet: {found}.",
                f"During {topic.title.lower()} on {found}, the operator flagged batch {batch} at {topic.equipment}.")[i % 3]
        yield dict(header=HEADER, source_id=f"DEV-SIM-{i+1:03}", occurred_on=found.isoformat(),
                   reported_on=(found + timedelta(days=i % 2)).isoformat(), batch_no=batch,
                   equipment_id=topic.equipment, process_step=topic.title, area=topic.dept,
                   raw_text=f"{HEADER}\n{lead} {incident}")


def corpus_files():
    for version in versions():
        yield version.path, version.markdown
    yield Path("deviations/history.jsonl"), "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in deviations()
    )
