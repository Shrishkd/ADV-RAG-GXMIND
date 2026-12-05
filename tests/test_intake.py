import pytest
from pydantic import ValidationError
from gxp.intake import Triage


def test_triage_requires_each_confidence_and_rationale():
    fields = dict(confidence=0.8,rationale="Record the discrepancy [C5]")
    valid = dict(severity=dict(value="minor",**fields), impact=dict(value="documentation",**fields),
                 capa=dict(value=False,**fields))
    assert Triage.model_validate(valid).capa.value is False
    valid["impact"]["confidence"] = 1.1
    with pytest.raises(ValidationError):
        Triage.model_validate(valid)
