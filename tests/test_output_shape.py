"""Only an output of the expected shape leaves this computer."""

import pytest

from atrium.ingest.join_output_parts import join_output_parts
from atrium.sync.redact_output import redact_output


def test_one_string_of_facts_is_one_fact() -> None:
    output = {"title": "T", "facts": "one fact", "open_ends": "one end"}
    assert join_output_parts(output) == "T\none fact\none end"
    assert redact_output(output) == output


@pytest.mark.parametrize(
    "output",
    [
        {"title": 7},
        {"title": ["a"]},
        {"summary": {"a": "b"}},
        {"facts": {"a": "b"}},
        {"facts": [{"a": "b"}]},
        {"facts": [7]},
        {"open_ends": [["a"]]},
        {"open_ends": 7},
        {"facts": False},
    ],
)
def test_any_other_shape_stays_here(output: dict) -> None:
    assert redact_output(output) is None


@pytest.mark.parametrize(
    "line",
    [
        'password: "four invented plain words"',
        "- **Contraseña**: " + "Zq7" + "mK9pL2xw",
        "curl -u user:" + "Zq7" + "mK9pL2xw",
    ],
)
def test_a_redacted_output_is_stable_for_the_server(line: str) -> None:
    sent = redact_output({"title": "T", "summary": line, "facts": line})
    assert sent is not None
    assert "invented" not in str(sent) and "mK9pL2xw" not in str(sent)
    assert redact_output(sent) == sent
