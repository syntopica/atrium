"""One interpretation of legacy list fields for retrieval, curation and status."""

import pytest

from atrium.curate.record_facts import record_facts
from atrium.ingest.join_output_parts import join_output_parts
from atrium.ledger.synthesis_record_detail import synthesis_record_detail
from atrium.synthesize.write_record import write_record


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("one fact", ["one fact"]),
        ('["one fact", "another"]', ["one fact", "another"]),
        (["valid", {"fact": "ignored"}, None], ["valid"]),
        ("[unfinished", ["[unfinished"]),
    ],
)
def test_projection_and_ledger_agree(tmp_path, raw, expected):
    key = "a" * 32
    output = {"facts": raw, "open_ends": raw}
    record = {"job_key": key, "output": output}
    write_record(tmp_path, key, record)
    detail = synthesis_record_detail(tmp_path, key, 0)
    assert detail is not None
    assert join_output_parts(output).splitlines() == expected * 2
    assert record_facts(record) == expected
    for name in ("facts", "openEnds"):
        assert detail["content"][name] == expected
        assert detail["record"][name] == len(expected)
