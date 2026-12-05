import pytest
from gxp.investigate import citations, evidence_gate


@pytest.mark.parametrize("text", ["Missing tag.", "No support. More text [C2]", "Unknown [C4]",
                                  "Prior [bad] valid [C2]", "Wrong [C2] trailing text"])
def test_reject_unverified_claims(text):
    with pytest.raises(ValueError):
        citations(text,[{"chunk_id":2}])


def test_valid_citation_and_evidence_gates():
    assert citations("Follow clause 5.2 [C2].",[{"chunk_id":2}]) == [2]
    thresholds = dict(min_top_score=.8,min_chunk_score=.5,min_supporting_chunks=2)
    assert evidence_gate([],thresholds) == "no_effective_entitled_clause"
    assert evidence_gate([{"score":.6}],thresholds) == "low_top_score"
    assert evidence_gate([{"score":.9}],thresholds) == "insufficient_support"
