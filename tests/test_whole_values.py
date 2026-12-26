"""A value opening with punctuation or ``$``, or closed by a bracket, is read whole."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9pL2xw"
_HIDDEN = (_V, "invented", "plain", "words", "rest9", "ab12cd34")


@pytest.mark.parametrize(
    "line",
    [
        'password: ",{v} rest9"',
        '{{"password":"}}{v}"}}',
        'password: " four invented plain words"',
        'password: "+ four invented words"',
        'password: "+{v} more words"',
        '{{\\"password\\": \\",{v} rest9\\"}}',
        "password: $ecret&{v}",
        "password=$ummer;{v}",
        "password: $abc*{v}",
        "password: $abc>{v}",
        "password: $abc|{v}",
        'password: "$ecret&{v}"',
        "tool --password $ecret&{v}",
        "curl -u user:$ecret*{v} https://example.com",
        'curl -u "user:$ecret&{v}" https://example.com',
        "export DB_PASSWORD={v},rest9",
        'api_key = "items[0]/wYb47X+| \\"token\\": "{v}',
        "(clave = `). clave = `<{v}",
        "Merchant key=<{v} && echo token => done",
        '(export DB_PASSWORD = {v},)<"}}',
        "Índice_password:\n{v}ab12cd34",
    ],
)
def test_the_value_goes_whole_and_stays_gone(line: str) -> None:
    out = redact_sensitive_text(line.format(v=_V))
    assert "[REDACTED:secret]" in out
    for part in _HIDDEN:
        assert part not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "the admin (password: {v}) works",
        "admin [password: {v}]",
        "(contraseña: {v}).",
        "(token: {v})",
        "(db_password=x{v})",
        "(DB_PASSWORD=x{v})",
        "[see (token: {v})].",
        "(run tool --token {v})",
        "(curl -u user:{v})",
    ],
)
def test_the_closer_around_a_credential_is_kept(line: str) -> None:
    out = redact_sensitive_text(line.format(v=_V))
    assert out == line.replace("x{v}", "{v}").replace("{v}", "[REDACTED:secret]")
    assert redact_sensitive_text(out) == out


def test_a_label_after_a_redacted_value_is_read_in_the_same_pass() -> None:
    out = redact_sensitive_text(f"see (contraseña = {_V}9 Contraseña = /etc/x/{_V} (")
    assert _V not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "password = getpass()",
        "export DB_PASSWORD=process.env.DB_PASSWORD,",
        "token = build(a[0])",
        "key: items[0]",
        "(password = getpass())",
        "password: $DB_PASSWORD;",
        "password: $DB_PASSWORD)",
        "password: ${X}&y=1",
        "password: $DB_PASSWORD && echo done",
        'if line.startswith("Key:") or done',
        'run("enter the password: ", value)',
    ],
)
def test_code_and_references_stay(line: str) -> None:
    assert redact_sensitive_text(line) == line
