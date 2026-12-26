"""Private key blocks never survive redaction, and the text around them does.

Keys are assembled at run time, so this file holds no string a secret scanner
would flag.
"""

from sentinel_alnum import SENTINEL_ALNUM as _ALNUM
from sentinel_hex import SENTINEL_HEX as _HEX

from atrium.session.redact_sensitive_text import redact_sensitive_text


def test_a_json_escaped_private_key_is_redacted() -> None:
    body = "MII" + _ALNUM[:60]
    text = (
        '"private_key": "-----BEGIN '
        + "PRIVATE KEY-----\\n"
        + body
        + '\\n-----END PRIVATE KEY-----\\n"'
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert "[REDACTED:private-key]" in redacted


def test_the_lines_after_a_one_line_escaped_private_key_stay() -> None:
    body = "MII" + _ALNUM[:60]
    text = (
        "-----BEGIN "
        + "PRIVATE KEY-----\\n"
        + body
        + '\\n-----END PRIVATE KEY-----\\n", "client_email": "bot@example.com"\n'
        + "Run pnpm install from package.json next."
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert '"client_email": "bot@example.com"' in redacted
    assert redacted.endswith("Run pnpm install from package.json next.")


def test_a_truncated_one_line_escaped_private_key_goes_and_the_rest_stays() -> None:
    body = "b3Bl" + _ALNUM[:60]
    text = (
        '"key": "-----BEGIN OPENSSH '
        + "PRIVATE KEY-----\\n"
        + body
        + "\\n"
        + body
        + '..." (truncated)\n'
        + "Run pnpm install from package.json next."
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert '..." (truncated)' in redacted
    assert redacted.endswith("Run pnpm install from package.json next.")


def test_an_assignment_value_ends_at_an_escaped_newline() -> None:
    value = _ALNUM[:32]
    redacted = redact_sensitive_text(f"KEY={value}\\nSTART=$(date)")
    assert redacted == "KEY=[REDACTED:secret]\\nSTART=$(date)"


def test_a_key_printed_with_line_numbers_still_goes_whole() -> None:
    body = "MII" + _ALNUM[:60]
    text = "\n".join(
        [
            "-----BEGIN RSA " + "PRIVATE KEY-----",
            "   12\t" + body,
            "> " + body,
            "-----END RSA PRIVATE KEY-----",
            "after",
        ]
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.endswith("after")


def test_a_quoted_begin_marker_with_its_key_below_and_no_end_still_goes() -> None:
    body = "MII" + _ALNUM[:60]
    text = "\n".join(
        [
            "key = '-----BEGIN RSA " + "PRIVATE KEY-----',",
            body,
            body,
            "... (output truncated)",
        ]
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.startswith("key = '[REDACTED:private-key]")


def test_a_truncated_key_takes_no_listing_after_it() -> None:
    body = "MII" + _ALNUM[:60]
    text = "\n".join(
        [
            "-----BEGIN RSA " + "PRIVATE KEY-----",
            body,
            "id | nif | name",
            "1 | B12345678 | Acme",
        ]
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.endswith("id | nif | name\n1 | B12345678 | Acme")


def test_a_double_escaped_private_key_goes_and_the_config_after_it_stays() -> None:
    body = "MII" + _ALNUM[:60]
    text = "\n".join(
        [
            '"key": "-----BEGIN ' + "PRIVATE KEY-----\\\\n" + body + "\\\\n",
            'databaseUrl: "postgres://db.example.test/app"',
            "host: db-123456",
            "identityFile: ~/.ssh/example_ed25519",
        ]
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert "host: db-123456" in redacted
    assert redacted.endswith("identityFile: ~/.ssh/example_ed25519")


def test_a_word_colon_line_after_a_begin_marker_opens_no_block() -> None:
    text = 'echo "-----BEGIN ' + 'PRIVATE KEY----- goes here"\nhost: db-123456'
    assert redact_sensitive_text(text) == text


def test_an_encrypted_key_with_its_rfc_1421_headers_goes_whole() -> None:
    body = "MII" + _ALNUM[:60]
    text = "\n".join(
        [
            "-----BEGIN RSA " + "PRIVATE KEY-----",
            "Proc-Type: 4,ENCRYPTED",
            "DEK-Info: AES-128-CBC," + _ALNUM[:32],
            "",
            body,
            "-----END RSA PRIVATE KEY-----",
            "after",
        ]
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert "DEK-Info" not in redacted
    assert redacted.endswith("after")


def test_an_escaped_encrypted_key_goes_with_its_headers() -> None:
    body = "MII" + _ALNUM[:60]
    text = (
        '"key": "-----BEGIN RSA ' + "PRIVATE KEY-----\\nProc-Type: 4,ENCRYPTED\\n"
        "DEK-Info: AES-128-CBC," + _HEX[:32] + "\\n\\n" + body + '\\n" and after'
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.endswith('" and after')


def test_a_placeholder_begin_marker_takes_no_prose_up_to_a_later_end_marker() -> None:
    text = "\n".join(
        [
            '"keys": "-----BEGIN OPENSSH ' + "PRIVATE KEY----- ... comment 'deploy'\",",
            '  "note": "gateway is the ProxyJump bastion for db-123456, see below",',
            '  "tail": "-----END OPENSSH PRIVATE KEY----- (end)"',
        ]
    )
    assert redact_sensitive_text(text) == text


def test_an_inline_key_after_a_placeholder_marker_still_goes() -> None:
    body = "MII" + _ALNUM[:60]
    text = (
        "see -----BEGIN " + "PRIVATE KEY----- ... in docs. key: -----BEGIN "
        "PRIVATE KEY----- " + body + " -----END PRIVATE KEY----- done"
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.endswith("done")


def test_a_truncated_inline_key_goes_and_the_text_after_its_end_stays() -> None:
    body = "b3B" + _ALNUM[:60]
    text = (
        "[[-----BEGIN OPENSSH "
        + "PRIVATE KEY-----"
        + body
        + "...-----END OPENSSH PRIVATE KEY-----]] notes.md"
    )
    redacted = redact_sensitive_text(text)
    assert body not in redacted
    assert redacted.endswith("-----]] notes.md")


def test_an_inline_key_with_no_end_marker_loses_its_body() -> None:
    body = "b3B" + _ALNUM[:60]
    redacted = redact_sensitive_text(
        "key -----BEGIN OPENSSH " + "PRIVATE KEY-----" + body + " (cut)"
    )
    assert body not in redacted
    assert redacted.endswith(" (cut)")


def test_a_key_written_as_a_json_list_of_lines_loses_every_line() -> None:
    line = "MII" + _ALNUM[:61]
    text = (
        '["-----BEGIN RSA '
        + 'PRIVATE KEY-----", "'
        + line
        + '", "'
        + line[::-1]
        + '", "-----END RSA PRIVATE KEY-----"]'
    )
    redacted = redact_sensitive_text(text)
    assert line not in redacted
    assert line[::-1] not in redacted
