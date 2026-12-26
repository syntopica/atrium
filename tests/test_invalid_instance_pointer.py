"""An unusable pointer cannot raise during hook execution."""

import pytest

from atrium.context.context_response import context_response
from atrium.state.state_directory import state_directory


@pytest.mark.parametrize("value", [b"", b"relative", b"~/missing", b"~/a\n~/b", b"\xff", b"/\x00"])
def test_invalid_pointer_falls_back_with_a_warning(value, isolated_home):
    pointer = isolated_home / ".config/atrium/instance"
    pointer.parent.mkdir(parents=True)
    pointer.write_bytes(value)
    assert state_directory() == isolated_home / ".atrium"
    response = context_response("q", None, None, 1, 50, "words", None)
    assert "configuration_legacy_default" in response["warnings"]
