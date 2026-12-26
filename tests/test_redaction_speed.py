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
        "atrium_",
        "atrium_a",
        "=key",
        "=token",
        ":token",
        "_PASSWORD=",
        "token=(",
        "--token=(",
        "--user=",
        "-u a:op://x|",
        "-----BEGIN PRIVATE KEY----- ",
        "-----BEGIN PRIVATE KEY-----\n",
        'password: ")',
        '"password": ",',
        "'token: ')",
        "token=)",
        "token=]).",
        "token=).",
        "(password: ",
        "password=$x&",
        "password: $x*)",
        '\\\\"',
        "_password",
        "Í",
        "Ía ",
        "export PASSWORD=",
        "export A_TOKEN=a1",
        'DB_PASSWORD="',
        "DB_KEY=a1\\$",
        "password=a\\(",
        "--token a1\\(",
        'DB_PASSWORD="a\\b" ',
        "-u a:'",
        '-u "a":"',
        '-u "a:',
        "--proxy-user a:\\'",
        "-U",
        "password=a\\)",
        "a\\)]",
        "A_B=x1;",
        "A_B=x1\\;",
        "A_KEY=abcdefgh;",
        "password=getpass();",
        "Token: aaaaaaaaaaaaaaaaaaaa/",
        "V)\\;",
        "token=a)\\",
        "a;b:",
        "a/--b",
        "password=abc12345;--a ",
        "\\n",
        "\\npassword=abcdefgh",
        "password=a\\",
        "clave ",
        "Contraseña token de ",
        "Authorization: Basic a/",
        "/authorization:",
    ],
)
def test_awkward_input_is_redacted_in_linear_time(unit: str) -> None:
    head = "curl " if unit.startswith(("-u", "-U", "--user", "--proxy-user")) else ""

    def seconds(size: int) -> float:
        text = head + unit * (size // len(unit))
        started = time.process_time()
        redact_sensitive_text(text)
        return time.process_time() - started

    spent = seconds(_SIZE)
    # A slow machine may pass 5 s; four times the text must then take about four
    # times as long, where a backtracking pattern takes sixteen.
    assert spent < 5 or spent < 8 * seconds(_SIZE // 4)
