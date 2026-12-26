"""Erased ids remain separate after an interrupted append."""

from atrium.erase.erased_conversations_file import erased_conversations_file
from atrium.erase.read_erased import read_erased
from atrium.erase.remember_erased import remember_erased


def test_cut_tail_does_not_absorb_retried_id(tmp_path):
    erased_conversations_file(tmp_path).write_bytes(b"first\nsec")
    remember_erased(tmp_path, ["second"])
    remember_erased(tmp_path, ["second"])
    assert read_erased(tmp_path) == {"first", "second"}
    assert erased_conversations_file(tmp_path).read_bytes() == b"first\nsecond\n"
