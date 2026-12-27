"""A refused correction must not initialize a new index."""

import pytest
from test_remember import EPISODE, _remember

from atrium.ingest.record_identity import record_identity
from atrium.synthesize.write_record import write_record


def test_missing_index_refuses_a_correction_without_creating_state(tmp_path):
    state = tmp_path / "state"
    with pytest.raises(ValueError, match="not a synthesized episode"):
        _remember(state, ["f" * 64])
    assert not state.exists()


def test_a_registry_without_its_index_keeps_the_statement_and_makes_no_index(tmp_path):
    state = tmp_path / "state"
    write_record(state / "synthesis", EPISODE["job_key"], EPISODE)
    episode = record_identity(f"synthesis/{EPISODE['conversation_id']}", EPISODE["episode_id"])
    receipt = _remember(state, [episode])
    assert not receipt["searchable_now"]
    assert (state / "synthesis" / "records" / f"{receipt['job_key']}.json").is_file()
    assert not (state / "index.sqlite3").exists()
    with pytest.raises(ValueError, match="not a synthesized episode"):
        _remember(state, ["f" * 64])
