"""Historical comparisons among the published synthetic training incidents."""
from datetime import date


def historical(db, user, fields, as_of, search):
    visible = db.execute("""SELECT 1 FROM user_role JOIN role USING(role_id)
        WHERE user_id=? AND name IN ('investigator','reviewer')""", (user,)).fetchone()
    if not visible or as_of is None:
        return {"matches":[], "recurrence":False, "counts":{}}
    rows = db.execute("""SELECT deviation_id,raw_text,occurred_on,equipment_id,process_step FROM deviation
        WHERE created_by=-1 AND occurred_on<=? AND reported_on<=? ORDER BY deviation_id""",
        (as_of.isoformat(), as_of.isoformat())).fetchall()
    counts = {"equipment_id":0,"process_step":0}
    try:
        boundary = as_of.replace(year=as_of.year-1)
    except ValueError:
        boundary = date(as_of.year-1, 2, 28)
    for _, _, occurred, equipment, step in rows:
        if date.fromisoformat(occurred) > boundary:
            for key, value in (("equipment_id",equipment),("process_step",step)):
                term = getattr(fields,key)
                if term and value and term.casefold() == value.casefold():
                    counts[key] += 1
    matches = []
    if rows:
        vectors = search.encode([r[1] for r in rows])
        scores = vectors @ search.encode([fields.summary])[0]
        for i in sorted(range(len(rows)),key=lambda i:-scores[i])[:5]:
            matches.append(dict(deviation_id=rows[i][0], occurred_on=rows[i][2],score=float(scores[i])))
    return {"matches":matches,"recurrence":max(counts.values()) >= 3,"counts":counts}
