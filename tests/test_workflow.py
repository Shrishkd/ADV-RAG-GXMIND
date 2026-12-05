"""Exercise persisted workflows with scripted model outputs, independently of model quality."""
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from gxp.audit import verify_chain
from gxp.db.session import session
from gxp.intake import Extraction, Triage
from gxp.investigate import investigate
from gxp.registry import register
from gxp.review import assessment_for, provision, sign
from gxp.seed import seed
from gxp.offline import loopback_only


class Search:
    embedder_id = "fixture"
    def dense(self, db, query, rows, texts):
        assert all(r["doc_number"]=="SOP-QA-004" and r["version_label"]=="01" for r in rows)
        return list(range(len(rows)))

    def scores(self, query, texts):
        return [1.0 if "24 hours" in t else .5 for t in texts]

    def encode(self, texts):
        return np.ones((len(texts),1),dtype="float32")


class Client:
    model = dict(id="fixture",path="fixture",sha256="a"*64,licence="test")
    params = dict(seed=42)
    def __init__(self, broken=False):
        self.broken = broken
        self.narratives = 0

    def generate(self, prompt, data, schema):
        if schema is Extraction:
            values = dict(occurred_on="2025-03-31",reported_on=None,product=None,batch_no=None,equipment_id="PK-07",
                          process_step="Line clearance",area=None,summary="Notify the quality desk",confidence=.9)
        else:
            tag = next(iter(data["passages"]))
            statement = f"The procedure requires notification [{tag}]"
            if schema is Triage:
                base = dict(rationale=statement,confidence=.8)
                values = dict(severity=dict(value="minor",**base),impact=dict(value="documentation",**base),
                              capa=dict(value=False,**base))
            else:
                self.narratives += 1
                values = dict(sentences=["Uncited" if self.broken else statement])
        return schema.model_validate(values),dict(model_sha256=self.model["sha256"],prompt_sha256=prompt["sha256"])


@pytest.mark.parametrize("broken",[False,True])
def test_intake_record_visibility_and_signature(tmp_path,broken):
    path = tmp_path/"flow.sqlite3"
    seed(Path("data"),path)
    with loopback_only(), session(path) as db:
        password = "fixture-password-only"
        uid = provision(db,"qa",password,"reviewer",["SOP-QA-004"])
        other = provision(db,"limited",password,"reviewer",[])
        client = Client(broken)
        prompts = register(db,{"llm":client.model})
        i,_,e = investigate(db,uid,"Notification discrepancy",date(2025,3,31),client,Search(),prompts,
                            dict(min_top_score=.8,min_chunk_score=.6,min_supporting_chunks=1))
        assert e["historical"]["recurrence"] and len(e["historical"]["matches"])==5
        with pytest.raises(PermissionError):
            assessment_for(db,other,i)
        if broken:
            assert e["reason"]=="narrative_citation_failure" and not e["sentences"]
            assert client.narratives==2
            with pytest.raises(ValueError):
                sign(db,"qa",password,i,"accept","Reviewed")
        else:
            with pytest.raises(PermissionError):
                sign(db,"qa","incorrect",i,"accept","Reviewed")
            sign(db,"qa",password,i,"accept_with_edits","Reviewed for accuracy","Clarified note","Edited note")
            assert assessment_for(db,uid,i)[0]=="accepted"
            with pytest.raises(ValueError):
                sign(db,"qa",password,i,"accept","Reviewed")
            assert db.execute("SELECT edited_text FROM review").fetchone()[0]=="Edited note"
        assert verify_chain(db) is None
