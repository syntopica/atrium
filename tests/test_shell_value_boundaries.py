"""Escaped spaces belong to the value, and a quoted curl user may contain spaces."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text


@pytest.mark.parametrize(
    ("head", "value", "tail"),
    [
        ("--password `", "first words Tail1234", "`"),
        ("db_password=", r"a\ Tail1234", " --next"),
        ("export DB_PASSWORD=", r"Head1234\ Tail1234", " --next"),
        ("--password ", r"a\ Tail1234", " --next"),
        (
            "curl -u user:",
            r"a\ Tail1234",
            " https://example.com",
        ),  # gitleaks:allow synthetic fixture
        ('curl -u "my user:', "Tail1234", '" https://example.com'),
        ("curl --user='my user:", "Tail1234", "' https://example.com"),
        ('curl -u "my user":', "Tail1234", " https://example.com"),
    ],
)
def test_shell_credentials_go_whole(head, value, tail):
    result = redact_sensitive_text(head + value + tail)
    assert result == head + "[REDACTED:secret]" + tail
    assert redact_sensitive_text(result) == result


@pytest.mark.parametrize(
    "head",
    [
        "password=",
        "export DB_PASSWORD=",
        "db_password=",
        "api_key=",
        "--token ",
        "--password ",
        "curl -u user:",
    ],
)
def test_escape_at_the_end_of_the_bounded_prefix(head):
    value = "A1" + "x" * 253 + r"\ Tail1234"
    assert redact_sensitive_text(head + value) == head + "[REDACTED:secret]"
