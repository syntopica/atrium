"""The session record passes through the archive's redaction policy."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text


def test_private_key_block_becomes_one_marker():
    text = (
        "before\n-----BEGIN RSA PRIVATE KEY-----\nMIIE\nAAAA\n-----END RSA PRIVATE KEY-----\nafter"
    )
    assert redact_sensitive_text(text) == "before\n[REDACTED:private-key]\nafter"


def test_assigned_password_and_api_key_lose_their_values():
    text = 'password: hunter2hunter2 and API_KEY="abcdefghijkl"'
    out = redact_sensitive_text(text)
    assert "hunter2hunter2" not in out
    assert "abcdefghijkl" not in out
    assert out.count("[REDACTED:secret]") == 2


def test_tokens_and_url_credentials_are_redacted():
    text = (
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ "
        "https://user:pass@example.com/x AKIAABCDEFGHIJKLMNOP"
    )
    out = redact_sensitive_text(text)
    assert "Bearer [REDACTED:token]" in out
    assert "ghp_" not in out
    assert "https://[REDACTED:credentials]@example.com/x" in out
    assert "[REDACTED:aws-access-key]" in out


def test_ordinary_prose_is_untouched():
    text = "The password rotation policy was decided on 2026-09-16; see docs/auth.md."
    assert redact_sensitive_text(text) == text


def test_a_database_url_password_is_redacted() -> None:
    secret = "pw" + "x9Zq7Lm2Kd"
    for scheme in ("postgres", "mysql", "redis", "smtp", "mongodb+srv"):
        out = redact_sensitive_text(f"{scheme}://admin:{secret}@db.invalid/app")
        assert secret not in out
        assert f"{scheme}://[REDACTED:credentials]@db.invalid/app" in out


def test_an_atrium_key_is_redacted_and_tool_names_are_not() -> None:
    for key in ("atrium_" + "A" * 43, "atrium_" + "aB3_-" * 8 + "xYz"):
        assert redact_sensitive_text(f"use {key} now") == "use [REDACTED:token] now"
    text = (
        "atrium_context atrium_remember "
        "atrium_context_is_built_from_the_records_of_one_ok "
        "atrium_the_name_of_a_long_ordinary_identifier_x_ok"
    )
    assert redact_sensitive_text(text) == text


_KEY_BODY = "aB3_-" * 8 + "xYz"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (r"line\n", ""),
        (r"line\t", ""),
        (r"line\r", ""),
        (r"line\u0022", ""),
        ("Bearer%20", ""),
        ("key=3D", ""),
        (r"\x0a", ""),
        (r"\x1b[32m", ""),
        ("x", ""),
        ("_", "_"),
        ("__", "__"),
        ("-", "-"),
        ("", "-suffix"),
        ("", "_suffix"),
        ("", "Zz9"),
    ],
)
def test_an_atrium_key_is_redacted_whatever_touches_it(before: str, after: str) -> None:
    for body in (_KEY_BODY, "A" * 43):
        out = redact_sensitive_text(before + "atrium_" + body + after)
        assert out.startswith(before + "[REDACTED:token]")
        assert body[:8] not in out
        assert redact_sensitive_text(out) == out


def test_long_lowercase_atrium_identifiers_stay() -> None:
    text = (
        r"atrium_remember_payload_with_a_long_descriptive_function_name "
        r"_atrium_context_ \natrium_remember"
    )
    assert redact_sensitive_text(text) == text


_V = "Zq7" + "mK9pL2xw"


@pytest.mark.parametrize(
    ("line", "name"),
    [
        ('{{"password": "{v}"}}', "password"),
        (r"{{\"client_secret\": \"{v}\"}}", "client_secret"),
        (r"{{\\\"client_secret\\\": \\\"{v}\\\"}}", "client_secret"),
        ("db_password={v}", "db_password"),
        ("export db_password={v}", "db_password"),
        ("aws_secret_access_key = {v}", "aws_secret_access_key"),
        ('dbPassword: "{v}"', "dbPassword"),
        ('"token": "{v}"', "token"),
        ("my_app_prod_db_admin_password: {v}", "admin_password"),
        ("- **Password:** {v}", "Password"),
        ("- **Contraseña**: {v}", "Contraseña"),
        ("- Contraseña: {v}", "Contraseña"),
        ("- Contraseña MySQL: {v}", "Contraseña MySQL"),
        ("Authorization: Basic {v}", "Authorization: Basic"),
        ('{{"authorization": "basic {v}"}}', "authorization"),
        ("curl " + "-u user:{v} https://example.com", "user:"),
        ("curl " + "-uuser:{v} https://example.com", "-uuser:"),
        ("curl -s " + '--user "user:{v}" https://example.com', "user:"),
        ("curl --user=user:{v}", "user:"),
        ("curl " + "-u :{v} https://example.com", "-u :"),
        ("curl " + "-u [REDACTED:token]:{v} https://example.com", "[REDACTED:token]:"),
        ("curl " + '-u "[REDACTED:token]:{v}" https://example.com', '"[REDACTED:token]:'),
        ("curl " + "--user=me[REDACTED:token]:{v}", "me[REDACTED:token]:"),
        ("curl " + '-u ":{v}" https://example.com', '-u ":'),
        (r"curl -H \"Accept: a; q=1\" " + "-u user:{v}", "user:"),
        (r"curl -d \"a|b\" " + "-u user:{v}", "user:"),
        ('curl -H "Accept: a; q=1" \\\n  -u user:{v}', "user:"),
        ("tool --password {v}", "--password"),
        ('tool --password "{v}" --force', "--force"),
        ("password: op://Vault/Item/password then db_password={v}", "op://Vault/Item/password"),
        ("password: $DB_PASSWORD token: {v}", "$DB_PASSWORD"),
    ],
)
def test_a_credential_value_goes_and_its_name_stays(line: str, name: str) -> None:
    out = redact_sensitive_text(line.format(v=_V))
    assert _V not in out
    assert name in out
    assert "[REDACTED:" in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        'password: "four invented plain words"',
        "db_password='one, two, three'",
        r'password: "quoted \"inner\" words here"',
        r"{\"password\": \"quoted \\\"inner\\\" words here\"}",
        "db_password: `four invented plain words`",
        'PASSWORD="four invented plain words"',
        'curl -u "user:four invented plain words"',
        r"curl -u \"user:ab;invented words\"",
        'tool --password "four invented plain words"',
    ],
)
def test_a_quoted_value_goes_whole(line: str) -> None:
    out = redact_sensitive_text(line)
    assert "[REDACTED:secret]" in out
    for word in ("invented", "two", "three", "inner", "words"):
        assert word not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "db_password: abcdefgh",
        "db_password: abcdEFGH here",
        "db_password=abc!defg here",
        "DB_PASSWORD=!!@@##%%",
        "DB_PASSWORD=84629175",
        "DB_PASSWORD=/ab12cd34ef",
    ],
)
def test_a_password_needs_no_digit(line: str) -> None:
    assert "[REDACTED:secret]" in redact_sensitive_text(line)


@pytest.mark.parametrize(
    "line",
    [
        "max_token = 4096",
        "password: str",
        "db_password: boolean;",
        "token_count: 12",
        "**Password policy:** rotate yearly",
        "op://Vault/Item/password",
        "password: op://Vault/Item/password",
        'password: "op://Invented Vault/Item/password"',
        "password: $DB_PASSWORD",
        "password=${DB_PASSWORD}",
        "DB_PASSWORD=$DB_PASS",
        'password: "$(op read op://Vault/Item/password)"',
        "password: <your-password>",
        "password: {{ db_password }}",
        "password: [REDACTED:secret]",
        "password_hash_algorithm: " + "argon2id-v19",
        "keyboard_layout: us-intl-2024",
        "cache_key: a1b2c3d4e5",
        "primary_key: a1b2c3d4e5",
        "site_key: a1b2c3d4e5",
        "idempotency_key: a1b2c3d4e5",
        "clave_primaria: id_usuario",
        "stop_key = 'Escape'",
        "The db_password: whatever the vault says",
        "docker run -u www-data:www-data image",
        "curl https://example.com | docker run " + "-u www-data:www-data image",
        r"curl https://example.com\ndocker run " + "-u www-data:www-data image",
        "curl -u user https://example.com",
        "curl -u [REDACTED:token] https://example.com",
        "curl -u [REDACTED:token]:[REDACTED:secret] https://example.com",
        "cat notes.txt | tool --password-stdin",
        "Pass the --password option to the command.",
        'print("Enter password:") or print("done")',
        "Authorization: Basic authentication",
        "secret: process.env.CLIENT_SECRET",
    ],
)
def test_references_names_and_prose_stay(line: str) -> None:
    assert redact_sensitive_text(line) == line


@pytest.mark.parametrize(
    "line",
    [
        'password: "Zq7 (mK9pL2xw) rest"',
        '"client_secret": ' + '"ab12.cd34.ef56"',
        "client_secret: " + '"abc.defgh1.ijk"',
        'db_password = "getpass()"',
        'password: "MY_PASSWORD_2"',
        "password: `Zq7[mK9pL2xw]`",
        'password: "$Zq7 (mK9pL2xw)"',
        'RESEND_API_KEY="re1(mK9pL2xw)"',
        "Merchant key: " + '"abc.defgh1.ijklmnop"',
        'tool --password "Zq7(mK9pL2xw)"',
    ],
)
def test_a_quoted_value_shaped_like_code_still_goes(line: str) -> None:
    out = redact_sensitive_text(line)
    assert "[REDACTED:secret]" in out
    for part in ("mK9pL2xw", "cd34", "defgh1", "getpass", "MY_PASSWORD_2"):
        assert part not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "password = getpass()",
        'password: "${DB_PASSWORD}"',
        'password: "{{ db password }}"',
        'password: "<your password>"',
    ],
)
def test_unquoted_code_and_quoted_placeholders_stay(line: str) -> None:
    assert redact_sensitive_text(line) == line


@pytest.mark.parametrize(
    "line",
    [
        "tool --token {v}",
        "tool --api-key {v} --force",
        "tool --db-password={v}",
        "tool --client-secret '{v}'",
        'tool --apiKey "{v}"',
    ],
)
def test_a_flag_ending_in_a_credential_word_loses_its_value(line: str) -> None:
    out = redact_sensitive_text(line.format(v=_V))
    assert _V not in out
    assert line.split()[1].split("=", maxsplit=1)[0] in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "line",
    [
        "tool --token-count 12",
        "tool --key-file ./certs/server1.pem",
        "tool --password-file secrets1.txt",
        "tool --public-key abcd1234efgh",
        "Set the --token flag before running.",
    ],
)
def test_other_flags_stay(line: str) -> None:
    assert redact_sensitive_text(line) == line


@pytest.mark.parametrize(
    "line",
    ["token={v}", "tool --token {v}", "curl -u user:{v}"],
)
def test_a_very_long_value_goes_to_its_end(line: str) -> None:
    out = redact_sensitive_text(line.format(v=_V * 100 + "TAIL9"))
    assert "TAIL9" not in out and _V not in out
