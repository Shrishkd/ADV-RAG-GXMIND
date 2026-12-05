from gxp.ingest import chunks


def test_overlap_is_local_to_heading():
    rows = list(chunks("# Front matter\n## 1 First\none two three four five\n### 1.1 Second\nsix seven", 3, 1))
    assert rows == [("1 First", "one two three", 3), ("1 First", "three four five", 3),
                    ("1.1 Second", "six seven", 2)]
