"""A password glued to a database client's ``-p`` leaves no record."""

import time

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

SECRET = "sentinel" + "-Value-42"


@pytest.mark.parametrize(
    ("head", "tail"),
    [
        ("mysql -u root -p", " shop"),
        ("mysqldump -uroot -p", " shop > dump.sql"),
        ("docker exec db mariadb-dump -uroot -p", " shop"),
        ("mysql -h db \\\n  -p", " shop"),
        ('mysql -p"', '" shop'),
        ("ssh host 'mysql -uroot -p", "'"),
        ('{"command":"mysql -uroot -p\\"', '\\" shop"}'),
        ("echo\\nmysql -uroot -p", "\\necho"),
        ("sshpass -p ", " ssh host"),
        ("sshpass -v -p ", " ssh -p 2222 host"),
        ("sshpass -P prompt -vp ", " ssh host"),
        ('mysql -uroot -e "select 1; select 2" -p', " shop"),
    ],
)
def test_the_password_is_replaced(head, tail):
    for secret in (SECRET, "local" + "_password", "20261" + "227"):
        redacted = redact_sensitive_text(head + secret + tail)

        assert redacted == f"{head}[REDACTED:secret]{tail}"
        assert redact_sensitive_text(redacted) == redacted


@pytest.mark.parametrize(
    "text",
    [
        "mysql -u root -p shop_database",
        'mysql -p"$MYSQL_ROOT_PASSWORD" shop',
        "mysql -p$MYSQL_ROOT_PASSWORD shop",
        "docker run --name mysql -p3306:3306 image",
        "docker run --name mysql -p127.0.0.1:3306:3306 image",
        "mysql is up; mkdir -pvvvvvvvvvvv",
        "the mysql-pod logs",
        "sshpass -e ssh -p 2222 host",
    ],
)
def test_ports_and_references_stay(text):
    assert redact_sensitive_text(text) == text


@pytest.mark.parametrize(
    ("head", "tail"),
    [
        ("mysql -h db & sshpass -p ", " ssh host"),
        ("the mysql box is reached with sshpass -p ", " ssh host"),
        ("sshpass -p x ssh host & mysql -p", ""),
        ('["mysql", "-uroot", "-p', '"]'),
        ('{"argv":["mysql","-p', '","shop"]}'),
        ('{\\"argv\\":[\\"mysql\\",\\"-p', '\\"]}'),
        ('["sshpass", "-p", "', '", "ssh", "host"]'),
        ('["sshpass", "-p', '", "ssh"]'),
        ('mysql "-p', '" shop'),
        ("mysql_upgrade -uroot -p", ""),
        ("mysql -Bp", " shop"),
        ("mysql -vvp", " shop"),
        ("sshpass -p", " ssh host"),
    ],
)
def test_short_and_numeric_passwords_go_from_every_form(head, tail):
    for secret in ("q7", "1234", "zzz"):
        redacted = redact_sensitive_text(head + secret + tail)

        assert redacted.endswith(f"[REDACTED:secret]{tail}"), redacted
        assert secret not in redacted
        assert redact_sensitive_text(redacted) == redacted


@pytest.mark.parametrize(
    "text",
    [
        "mysql --port=3306 -P3306 --protocol=tcp shop",
        "mysql -uroot -P 3306 -p shop",
        '["mysql", "-p", "shop"]',
        'echo "mysql -p" and "more"',
        "docker run --name mysql -p 3306:3306 image",
        "docker run -d mysql -p3306",
        "sshpass -f secret.txt ssh -p 22 host",
        'sshpass -p "$SSHPASS" ssh host',
    ],
)
def test_flags_ports_and_references_of_every_form_stay(text):
    assert redact_sensitive_text(text) == text


def test_a_long_run_of_sshpass_options_takes_linear_time():
    started = time.monotonic()
    redact_sensitive_text("sshpass " + "-v " * 100_000)
    redact_sensitive_text("sshpass " + "\\" * 100_000)

    assert time.monotonic() - started < 3


def test_a_long_run_of_backslashes_takes_linear_time():
    started = time.monotonic()
    redact_sensitive_text("mysql " + "\\" * 200_000)

    assert time.monotonic() - started < 3
