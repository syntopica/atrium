import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9" + "pL2xw"


@pytest.mark.parametrize(
    "head",
    ["password=", "password: ", "DB_PASSWORD=", "export DB_PASSWORD=", "token=", "--token "],
)
@pytest.mark.parametrize("tail", ["\\(rest9", "\\)rest9", "\\(x\\)", "\\[1\\]", "\\)", "\\(\\)"])
def test_an_escaped_bracket_is_not_code(head: str, tail: str) -> None:
    out = redact_sensitive_text(head + _V + tail)
    assert out == head + "[REDACTED:secret]"
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line", ["password = getpass()", "token = build(a[0])", "KEY=process.argv[3]"]
)
def test_code_still_stays(line: str) -> None:
    assert redact_sensitive_text(line) == line


def test_a_bracket_around_an_escaped_one_stays_outside() -> None:
    out = redact_sensitive_text("(password=" + _V + "\\))")
    assert out == "(password=[REDACTED:secret])"
