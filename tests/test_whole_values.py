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


@pytest.mark.parametrize(
    "line",
    [
        'DB_PASSWORD="correct-horse-' + 'battery"',
        'SSH_PASSPHRASE="winter' + 'morning"',
        'DB_PASSWORD="Zq7m\\K9p' + 'L2xw"',
        'DB_PASSWORD="abcd1234\\K9p' + 'L2xw"',
        "DB_PASSWORD='Zq7mK9`p" + "L2xw'",
        'DB_PASSWORD="ab12://cd' + '34ef"',
        'export DB_PASSWORD="correct-horse-' + 'battery"',
    ],
)
def test_a_quoted_value_after_an_uppercase_password_name_goes_whole(line: str) -> None:
    out = redact_sensitive_text(line)
    name, quote = line.split("=", maxsplit=1)[0], line[-1]
    assert out == f"{name}={quote}[REDACTED:secret]{quote}"
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "DB_PASSWORD=correct-horse-" + "battery",
        "DB_PASSWORD=change" + "me",
    ],
)
def test_an_unquoted_value_after_an_uppercase_password_name_goes_whole(line: str) -> None:
    assert redact_sensitive_text(line) == "DB_PASSWORD=[REDACTED:secret]"


@pytest.mark.parametrize(
    "line",
    [
        'MAX_TOKENS="4096' + 'abcd"',
        'STORAGE_KEY="user_prefs' + '_v2"',
        'DB_PASSWORD="$DB_PASSWORD"',
        'DB_PASSWORD="<your-password>"',
    ],
)
def test_what_the_uppercase_rule_spares_stays(line: str) -> None:
    assert redact_sensitive_text(line) == line


@pytest.mark.parametrize(
    ("head", "secret", "tail"),
    [
        ("export DB_PASSWORD=", _V + "\\$rest9", ""),
        ("export DB_PASSWORD=", _V + "\\!rest9", " next"),
        ("DB_PASSWORD=", _V + "\\$rest9", ""),
        ("DB_PASSWORD=", _V + "\\!rest9", " next"),
        ("export DB_PASSWORD=", _V, "\\nnext line"),
        ("DB_PASSWORD=", _V, "\\nnext line"),
        ("DB_PASSWORD=", _V + "\\(x)", ""),
        ("--password ", _V + "\\$rest9", ""),
        ("--token ", _V + "\\(x)", ""),
        ("curl -u user:", _V + "\\!rest9", " https://example.com"),
    ],
)
def test_a_shell_escape_does_not_cut_a_value(head: str, secret: str, tail: str) -> None:
    out = redact_sensitive_text(head + secret + tail)
    assert out == f"{head}[REDACTED:secret]{tail}"
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("rest", [".)x9", ".].Zq7m"])
def test_a_reference_with_more_of_the_value_after_it_goes_whole(rest: str) -> None:
    out = redact_sensitive_text("curl -u user:$abc" + rest)
    assert out == "curl -u user:[REDACTED:secret]"
