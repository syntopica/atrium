"""The filter runs in every prompt hook: no input may make a pattern backtrack."""

import time

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_SIZE = 200_000


@pytest.mark.parametrize(
    "unit",
    [
        "a_",
        "a-",
        "a.",
        "a ",
        " ",
        '"',
        "'",
        "`",
        "\\",
        '\\"',
        "-u ",
        "-u",
        "**",
        "password",
        "password ",
        "password: ",
        'password: \\"',
        'password:"',
        "curl ",
        'curl "',
        "--password ",
        "Authorization: ",
        "://",
        "Bearer ",
    ],
)
def test_awkward_input_is_redacted_in_linear_time(unit: str) -> None:
    head = "curl " if unit.startswith("-u") else ""
    text = head + unit * (_SIZE // len(unit))
    started = time.perf_counter()
    redact_sensitive_text(text)
    assert time.perf_counter() - started < 5
