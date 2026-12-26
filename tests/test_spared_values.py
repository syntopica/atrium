from collections.abc import Callable

import pytest

from atrium.session.redact_assigned_secrets import redact_assigned_secrets
from atrium.session.redact_credential_flags import redact_credential_flags
from atrium.session.redact_environment_secret_assignments import (
    redact_environment_secret_assignments,
)
from atrium.session.redact_labelled_inline_secrets import redact_labelled_inline_secrets
from atrium.session.redact_named_secrets import redact_named_secrets
from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9" + "pL2xw"
_LONG = _V + "kR8tN3"


@pytest.mark.parametrize("separator", [";", "&", ",", "\\;", "\\&", " "])
@pytest.mark.parametrize("spared", ["APP_REGION=us-east-1", "API_KEY=getenv(x)", "a_key=abcdefgh"])
def test_a_spared_assignment_does_not_hide_the_next(spared: str, separator: str) -> None:
    text = spared + separator + "DB_PASSWORD=" + _V
    out = redact_sensitive_text(text)
    assert _V not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    ("rule", "spared", "name", "secret"),
    [
        (redact_environment_secret_assignments, "APP_REGION=us-east-1;", "DB_PASSWORD=", _V),
        (redact_assigned_secrets, "password=getpass();", "password=", _V),
        (redact_labelled_inline_secrets, "Token: aaaaaaaaaaaaaaaaaaaa/", "Token: ", _LONG),
        (redact_named_secrets, "password: getpass();", "password: ", _V),
        (redact_credential_flags, "--token=getenv(x);", "--token=", _V),
    ],
)
def test_each_rule_reads_on_after_what_it_spares(
    rule: Callable[[str], str], spared: str, name: str, secret: str
) -> None:
    assert rule(spared + name + secret) == spared + name + "[REDACTED:secret]"


@pytest.mark.parametrize("rule", [redact_environment_secret_assignments, redact_assigned_secrets])
def test_a_long_value_still_goes_whole(rule: Callable[[str], str]) -> None:
    assert rule("password=x PASSWORD=" + _V * 60) == "password=x PASSWORD=[REDACTED:secret]"


@pytest.mark.parametrize("head", ["(run --token ", "(export DB_TOKEN=", "(export API_KEY="])
@pytest.mark.parametrize("tail", [")\\\n", ")\\;", ")\\", ")\\&", ")\\;echo done", "]\\;", ")&"])
def test_a_bracket_before_a_backslash_closes_the_text_around(head: str, tail: str) -> None:
    out = redact_sensitive_text(head + _V + tail)
    assert out == head + "[REDACTED:secret]" + tail
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("separator", [";", "&", ",", "|", "/"])
@pytest.mark.parametrize("head", ["DB_PASSWORD=", "export DB_TOKEN=", "api_key=", "--token="])
def test_a_spared_value_after_a_secret_does_not_spare_it(head: str, separator: str) -> None:
    out = redact_sensitive_text(head + _LONG + separator + "KEY=$(cat f)")
    assert _LONG not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("join", [";", "&", "\\;", "|"])
@pytest.mark.parametrize("head", ["password=", "export DB_PASSWORD="])
def test_a_secret_does_not_take_the_next_label_with_it(head: str, join: str) -> None:
    out = redact_sensitive_text(head + _V + join + "api_key: " + _LONG + " next")
    assert _V not in out
    assert _LONG not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize(
    "head", ["password=<yours>", "DB_PASSWORD=" + _V, "export API_KEY=" + _V, "token=" + _V]
)
@pytest.mark.parametrize(
    "tail",
    ["/--password ", ";--token ", "/curl -u user:", ";password = ", "&api_key= ", "|token: "],
)
def test_a_secret_does_not_take_the_next_flag_or_command(head: str, tail: str) -> None:
    out = redact_sensitive_text(head + tail + _LONG)
    assert _LONG not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("head", ["(run --token ", "export DB_TOKEN=", "password="])
@pytest.mark.parametrize(
    "tail",
    [")&x=1", ")&--key-file /etc/app/key", ")&Client secret: x", ")&" + "cur" + "l -u user:x"],
)
def test_a_bracket_before_a_joined_name_does_not_spare_the_secret(head: str, tail: str) -> None:
    out = redact_sensitive_text(head + _V + tail)
    assert _V not in out
    assert redact_sensitive_text(out) == out
