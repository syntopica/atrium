"""The offline window choice keeps the head unless a later part matches better."""

import re
from types import SimpleNamespace
from typing import Any

import pytest

from benchmarks.memory_compare.focused_window import focused_window


class _Words:
    def encode(self, text: str, add_special_tokens: bool) -> Any:
        assert not add_special_tokens
        return SimpleNamespace(offsets=[m.span() for m in re.finditer(r"\S+", text)])


TEXT = "alpha beta gamma delta epsilon zeta theta iota kappa lambda"


@pytest.mark.parametrize(
    ("query", "room", "expected"),
    [
        ("lambda", 10, TEXT),
        ("where is kappa lambda", 4, "theta iota kappa lambda"),
        ("where is Epsilon", 4, "gamma delta epsilon zeta"),
        ("where is Epsilon and theta", 4, "epsilon zeta theta iota"),
        ("unrelated words", 4, "alpha beta gamma delta"),
        ("", 4, "alpha beta gamma delta"),
        ("lambda", 1, "lambda"),
    ],
)
def test_window_follows_the_question_and_ties_keep_the_head(
    query: str, room: int, expected: str
) -> None:
    assert focused_window(_Words(), query, TEXT, room) == expected  # type: ignore[arg-type]


def test_room_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        focused_window(_Words(), "alpha", TEXT, 0)  # type: ignore[arg-type]
