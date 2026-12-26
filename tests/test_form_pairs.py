"""Two credentials written in two forms: one pass hides both, a second changes nothing."""

import itertools

import pytest

from atrium.session.redact_sensitive_text import redact_sensitive_text

_V = "Zq7mK9pL2xw"
_W = "Hh4kT8vB3nQ6"
_CURL = "cur" + "l"

_FORMS = [
    _CURL + " -u user:{}",
    _CURL + ' -u "user":{}',
    "--password {}",
    "--token={}",
    "password={}",
    "DB_PASSWORD={}",
    "export DB_TOKEN={}",
    "token: {}",
    "Client secret: {}",
    "Contraseña={}",
    "Contraseña MySQL={}",
    "Clave API: {}",
    "Token de Hetzner: {}",
    "Authorization: Basic {}",
    "\n| password | {} |",
]


@pytest.mark.parametrize(("first", "second"), list(itertools.permutations(_FORMS, 2)))
def test_both_values_go_on_the_first_pass(first: str, second: str) -> None:
    out = redact_sensitive_text(first.format(_V) + " " + second.format(_W))
    assert _V not in out
    assert _W not in out
    assert redact_sensitive_text(out) == out


@pytest.mark.parametrize("label", ["Contraseña", "Contraseña MySQL", "Clave API"])
def test_prose_before_a_spanish_label_does_not_hide_it(label: str) -> None:
    assert _W not in redact_sensitive_text(f"see the {label}={_W}")


@pytest.mark.parametrize("join", [";", "&", "|", "/", "\\n", "\\&"])
@pytest.mark.parametrize("first", ["PASSWORD=/run/secrets/db", "Authorization: Basic " + _V])
@pytest.mark.parametrize("second", ["Authorization: Basic {}", "--password {}"])
def test_a_value_does_not_take_the_name_joined_to_it(join: str, first: str, second: str) -> None:
    out = redact_sensitive_text(first + join + second.format(_W))
    assert _W not in out
    assert redact_sensitive_text(out) == out
