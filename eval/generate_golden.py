"""Rebuild the deterministic synthetic evaluation cases from independent expected labels."""
import json
from pathlib import Path
from gxp.fixtures import HEADER, TOPICS

OUTSIDE = ("payroll withholding", "parking permit", "cafeteria menu", "travel reimbursement",
           "dental insurance", "conference registration", "printer warranty", "library renewal",
           "holiday booking", "uniform reimbursement", "bicycle storage", "sports membership",
           "bus route", "mobile phone allowance")


def cases():
    for i in range(50):
        batch = f"EVAL-{i+1:03}"
        year = 2024 + (i // 12) % 3
        day = f"{year}-09-15"
        outside = i >= 36
        topic = TOPICS[i % 12]
        if outside:
            text = f"On {day} ticket {batch} asked for the {OUTSIDE[i-36]} policy. What is the applicable requirement?"
            labels = {}
            expected = {"occurred_on":day,"equipment_id":None,"product":None}
            clauses = []
        else:
            obs = topic.observation if year == 2024 else topic.second_observation
            text = (f"On {day} during {topic.title.lower()}, batch {batch} on {topic.equipment}: "
                    f"{obs} Which required check applies to the {topic.field}?")
            if year == 2024:
                text += " This was an isolated documentation omission; the underlying check was witnessed."
                labels = dict(severity="minor", impact="documentation", capa=False)
            elif year == 2025:
                text += " The equipment fault recurred after two repairs and interrupted the operation."
                labels = dict(severity="major", impact="equipment", capa=True)
            else:
                text += " The investigation confirmed an affected product had already reached patients."
                labels = dict(severity="critical", impact="product", capa=True)
            expected = dict(occurred_on=day,batch_no=batch,equipment_id=topic.equipment,product=None)
            version = min(year-2023,len(topic.actions))
            clauses = [f"SOP-QA-{i%12+1:03}/v{version:02}/5.2"]
        yield dict(header=HEADER,id=f"GXP-{i+1:03}",split="calibration" if i%5==0 else "holdout",
                   input=text,as_of=day,extracted=expected,triage=labels,clauses=clauses,expect_abstain=outside)


if __name__ == "__main__":
    Path("data/golden/gxp.jsonl").write_text("".join(json.dumps(c,ensure_ascii=False)+"\n" for c in cases()),
                                            encoding="utf-8",newline="\n")
