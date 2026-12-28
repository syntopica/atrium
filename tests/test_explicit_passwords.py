"""A password field protects literal values independently of token shape."""

import pytest

from atrium.session.redact_environment_secret_assignments import (
    redact_environment_secret_assignments,
)
from atrium.session.redact_sensitive_text import redact_sensitive_text


@pytest.mark.parametrize(
    "prefix", ["MYSQL_PWD=", "PGPASSWORD=", "DB_PASSWORD=", "tool --password ", "tool --password="]
)
def test_explicit_password_literals(prefix: str) -> None:
    for length in range(1, 65):
        for value in ("q" * length, "8" * length, ("q7" * 32)[:length]):
            text = redact_sensitive_text(f"{prefix}{value} next")
            assert text == f"{prefix}[REDACTED:secret] next"
            assert redact_sensitive_text(text) == text


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ('export MYSQL_PWD="', '" mysql'),
        ("PGPASSWORD = '", "' psql"),
        ("DB_PASSWORD=", ""),
        ('tool --password "', '" --force'),
        ("tool --password='", "'"),
    ],
)
def test_short_password_is_replaced_whole(before: str, after: str) -> None:
    assert redact_sensitive_text(f"{before}q5yx7ab{after}") == f"{before}[REDACTED:secret]{after}"


@pytest.mark.parametrize(
    "value", ["Q" + "5" * 16, "7Junipers", ",", "option", "to", "q7[xyz", "q7(xyz", "q7[xyz]"]
)
def test_password_literals_that_resemble_other_fields(value: str) -> None:
    for prefix in ("PGPASSWORD=", "tool --password ", "tool --password="):
        assert redact_sensitive_text(prefix + value) == prefix + "[REDACTED:secret]"


@pytest.mark.parametrize("name", ["MYSQL_PWD", "PGPASSWORD", "DB_PASSWORD"])
def test_environment_reader_covers_variables_outside_named_labels(name: str) -> None:
    source = f"-{name}=q next"
    expected = f"-{name}=[REDACTED:secret] next"
    assert redact_environment_secret_assignments(source) == expected
    assert redact_sensitive_text(source) == expected


@pytest.mark.parametrize("value", ["abc tail", " abc tail", r"abc \"inner\" tail", "/abc tail"])
def test_quoted_password_outside_a_named_label(value: str) -> None:
    source = f'-PGPASSWORD="{value}" next'
    expected = '-PGPASSWORD="[REDACTED:secret]" next'
    assert redact_environment_secret_assignments(source) == expected
    assert redact_sensitive_text(source) == expected
    assert redact_sensitive_text(expected) == expected


def test_quoted_password_flag_is_read_before_generic_assignments() -> None:
    value = "q" * 12 + " tail"
    source = f'tool --password="{value}" --next'
    assert redact_sensitive_text(source) == 'tool --password="[REDACTED:secret]" --next'


@pytest.mark.parametrize(
    "text",
    [
        "PWD=workspace2024 OLDPWD=workspace2025",
        "OLD_PWD=workspace2024",
        "MYSQL_PWD=$DB_PASS",
        'MYSQL_PWD="${DB_PASS}"',
        "PGPASSWORD=op://Vault/Item/password",
        '-PGPASSWORD="op://Sample Vault/Item/password"',
        '-PGPASSWORD="$DB_PASS"',
        "PGPASSWORD=process.argv[3]",
        "PGPASSWORD=getpass()",
        "PGPASSWORD=os.getenv('PGPASSWORD').strip()",
        "DB_PASSWORD=process.argv[3].trim()",
        "PGPASSWORD=[REDACTED:token]",
        "DB_PASSWORD=[HOME]/vault",
        'PGPASSWORD=os.environ["DB_PASSWORD"]',
        "DB_PASSWORD = config.env.DB_PASSWORD,",
        "DB_PASSWORD=$(op read op://Vault/Item/password)",
        "DB_PASSWORD=<your-password>",
        "DB_PASSWORD=<your password>",
        "DB_PASSWORD={{ db_password }}",
        "DB_PASSWORD=",
        "DB_PASSWORD=********",
        "DB_PASSWORD=****",
        'tool --password="********"',
        "tool --password '$DB_PASS'",
        "tool --password=<password>",
        "tool --password --verbose",
        "tool --password-file secrets1.txt --password-stdin",
        "Pass the --password option to the command.",
        "The --password parameter is required.",
        "tool --password is required.",
        "Use --password to log in.",
        "Provide --password in the command.",
        "The password rotation policy changed.",
        "password: str",
        "API_KEY=q7",
    ],
)
def test_password_references_placeholders_and_prose_stay(text: str) -> None:
    assert redact_sensitive_text(text) == text
