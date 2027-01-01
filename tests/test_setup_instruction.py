"""Verify imperative setup cues independently of the link resolver."""

import pytest

from atrium.reviewed.dependency_span import dependency_span


@pytest.mark.parametrize(
    ("before", "after", "matched"),
    [
        ("1. Follow the ", ".", True),
        ("Sigue la ", ".", True),
        ("- Complete the ", " steps.", True),
        ("Crea el entorno usando las\n", ".", True),
        ("Do not follow the ", ".", False),
        ("No siga la ", ".", False),
        ("See the ", ".", False),
        ("Follow the ", "?", False),
        ("Follow the ", " only if needed.", False),
        ("If necessary, create a folder using the ", ".", False),
    ],
)
def test_setup_instruction(before, after, matched):
    link = "[setup](install.md)"
    span = dependency_span(before + link + after, len(before), len(before + link))
    if matched:
        assert span and span["reason"] == "setup_instruction"
        assert span["end"] == len(before + link)
    else:
        assert span is None
