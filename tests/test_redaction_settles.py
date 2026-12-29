"""A redacted text keeps joined names, gains no NUL and is left alone by a second pass."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_VALUE = "Xy7" + "q" * 9
_OTHER = "Zk4" + "w" * 9
_GOOGLE = "AIza" + "b7" * 17 + "c"


@pytest.mark.parametrize("gap", [" : ", "  = ", " " * 40 + ": "])
def test_joined_name_with_a_spaced_separator_is_kept(gap: str) -> None:
    redacted = redact_sensitive_text(f"password: {_VALUE};api_key{gap}{_OTHER}")
    assert ";api_key" in redacted
    assert _VALUE not in redacted
    assert _OTHER not in redacted


def test_no_nul_is_left_when_a_redaction_takes_the_escape_before_a_mark() -> None:
    assert "\0" not in redact_sensitive_text("api_key :=op://v/i/f\\ncurl = $HOME`")


def test_token_glued_to_a_hidden_one_goes_in_the_same_call() -> None:
    redacted = redact_sensitive_text(_GOOGLE * 3)
    assert _GOOGLE not in redacted
    assert redact_sensitive_text(redacted) == redacted


def test_joined_curl_command_is_still_read() -> None:
    redacted = redact_sensitive_text(f"password: {_VALUE};curl -u me:{_OTHER}")
    assert ";curl -u me:" in redacted
    assert _OTHER not in redacted


def test_value_glued_to_a_credential_word_stays_hidden() -> None:
    redacted = redact_sensitive_text(f"password: {_VALUE}&{_OTHER}client_secret : abc")
    assert _OTHER not in redacted
