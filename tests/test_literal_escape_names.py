"""A literal line break or tab before a name, a flag or ``curl`` starts it."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9pL2xw"
_CURL = "cur" + "l"


@pytest.mark.parametrize("edge", ["\\n", "\\t", "\\r\\n", "\\\\n"])
@pytest.mark.parametrize(
    "head",
    [
        "password=",
        "password: ",
        "token: ",
        "token=",
        "secret=",
        "api_key=",
        "DB_PASSWORD=",
        "export DB_TOKEN=",
        "Client secret: ",
        "Contraseña=",
        "--password ",
        "--token=",
        _CURL + " -u user:",
        _CURL + " --user user:",
        "Authorization: Basic ",
    ],
)
def test_the_name_after_a_literal_escape_is_seen(edge: str, head: str) -> None:
    out = redact_sensitive_text("x" + edge + head + _V)
    assert _V not in out
    assert out.startswith("x" + edge + head[:3])
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("text", ["x\\token=" + _V, "x\\refresh_token=" + _V])
def test_a_name_that_holds_the_escape_letter_is_still_seen(text: str) -> None:
    assert _V not in redact_sensitive_text(text)


@pytest.mark.parametrize("text", ["a\\nb\\tc", "x\\nnote: ok", "\x00 \\n\x00", "x\\ntotal=4096"])
def test_text_without_a_credential_is_unchanged(text: str) -> None:
    assert redact_sensitive_text(text) == text


@pytest.mark.parametrize("head", ["password=/run/secrets/db", "password=abc12345xy"])
@pytest.mark.parametrize("name", ["password: ", "Token de Hetzner: ", _CURL + " -u user:"])
def test_a_value_ends_at_a_literal_escape(head: str, name: str) -> None:
    out = redact_sensitive_text(head + "\\n" + name + _V)
    assert _V not in out
    assert "\\n" + name in out


@pytest.mark.parametrize("value", [r"\nq4qa7q3xx", r">9a\r+1a24q7", r"qc8\tY4a4zz"])
def test_an_escape_that_opens_no_name_stays_inside_the_value(value: str) -> None:
    out = redact_sensitive_text(f"(api_key:{value}, x=1")
    assert out == "(api_key:[REDACTED:secret], x=1"
