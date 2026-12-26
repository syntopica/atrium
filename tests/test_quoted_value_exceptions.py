"""Which quoted values stay after a label that is not a password word."""

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_STAYING = (
    "CONTEXT7_API_KEY",
    "[HOME]/.ssh/id_ed25519",
    "~/certs/live/server1.pem",
    "/etc/ssl/private/server1.pem",
)


@pytest.mark.parametrize("label", ["api_key: ", "client_secret = ", '"token": ', "API_KEY="])
@pytest.mark.parametrize("value", _STAYING)
def test_a_variable_name_or_path_stays_after_a_key_or_token(label: str, value: str) -> None:
    line = f'{label}"{value}"'
    assert redact_sensitive_text(line) == line


@pytest.mark.parametrize("label", ["password: ", "db_password = ", "DB_PASSWORD=", "passwd: "])
@pytest.mark.parametrize("value", [*_STAYING, "MY_PASSWORD_2"])
def test_a_variable_name_or_path_goes_after_a_password_word(label: str, value: str) -> None:
    out = redact_sensitive_text(f'{label}"{value}"')
    assert value not in out
    assert "[REDACTED:secret]" in out


@pytest.mark.parametrize(
    "line",
    [
        '"api_key": ' + '"ABCD1234EFGH5678"',
        "api_key: " + '"abcd_1234_efgh"',
        'api_key: "/Zq7mK9pL2xw/ab12cd34"',
        'api_key: "~/Zq7mK9pL2xw"',
        'secret_key: "Zq7/mK9p/L2xw.pem9"',
    ],
)
def test_other_quoted_values_go(line: str) -> None:
    value = line.rsplit('"', 2)[1]
    assert value not in redact_sensitive_text(line)
