from pathlib import Path
import json

from gxp.fixtures import HEADER,versions


def test_golden_expected_clauses_exist_in_dated_versions():
    cases = [json.loads(s) for s in Path("data/golden/gxp.jsonl").read_text("utf-8").splitlines()]
    assert len(cases)==len({c["id"] for c in cases})==50
    assert sum(c["expect_abstain"] for c in cases)>=12
    assert sum(c["split"]=="holdout" for c in cases)==40
    for case in cases:
        assert case["header"]==HEADER
        if not case["expect_abstain"]:
            expected, = case["clauses"]
            version, = [v for v in versions() if expected==f"{v.number}/v{v.label}/5.2"]
            assert version.start <= case["as_of"] and (not version.end or case["as_of"]<version.end)
