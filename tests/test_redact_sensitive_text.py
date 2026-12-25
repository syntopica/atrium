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
