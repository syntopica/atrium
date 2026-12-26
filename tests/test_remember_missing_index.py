"""A refused correction must not initialize a new index."""

import pytest
from test_remember import _remember


def test_missing_index_refuses_a_correction_without_creating_state(tmp_path):
    state = tmp_path / "state"
    with pytest.raises(ValueError, match="not a synthesized episode"):
        _remember(state, ["f" * 64])
    assert not state.exists()
