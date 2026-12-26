"""A decision ledger that cannot be fully understood must not be acted on."""

import json

import pytest

from atrium.forget.forgotten_ids import forgotten_ids
from atrium.forget.ledger_events import ledger_events
from atrium.review.review_states import review_states
from atrium.server.extends_ledger import extends_ledger

FORGET = {"record_id": "r1", "event": "forget"}


def _write(path, *events, tail=b""):
    path.write_bytes(b"".join(json.dumps(e).encode() + b"\n" for e in events) + tail)
    return path


def test_a_write_cut_inside_a_multibyte_character_leaves_the_ledger_readable(tmp_path):
    ledger = _write(tmp_path / "l", FORGET, tail='{"detail": "é'.encode()[:-1])

    assert ledger_events(ledger) == [FORGET]


def test_a_complete_line_that_is_not_utf8_names_its_line(tmp_path):
    ledger = _write(tmp_path / "l", FORGET, tail=b"\xc3\n")

    with pytest.raises(ValueError, match=":2 is not valid JSON"):
        ledger_events(ledger)


@pytest.mark.parametrize(
    "bad",
    [
        {"record_id": "r2", "event": "purge"},
        {"record_id": "", "event": "forget"},
        {"event": "forget"},
        ["r2", "forget"],
    ],
)
def test_a_forget_ledger_with_an_unknown_event_fails_closed(tmp_path, bad):
    ledger = _write(tmp_path / "l", FORGET, bad)

    with pytest.raises(ValueError, match=":2 is not a decision"):
        forgotten_ids(ledger)


def test_a_review_ledger_with_an_unknown_event_fails_closed(tmp_path):
    ledger = _write(
        tmp_path / "l",
        {"record_id": "r1", "event": "accept"},
        {"record_id": "r1", "event": "revoke"},
    )

    with pytest.raises(ValueError, match=":2 is not a decision"):
        review_states(ledger)


def test_a_cut_tail_in_the_stored_ledger_does_not_block_its_extension(tmp_path):
    ledger = _write(tmp_path / "l", FORGET, tail=b'{"record_')

    assert extends_ledger(ledger, json.dumps(FORGET).encode() + b"\n")
