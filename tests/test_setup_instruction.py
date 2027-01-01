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
        ("Antes de ejecutar el ejemplo, completa las ", ".", True),
        ("Sigue las ", ".", True),
        ("Before starting the test, follow the ", ".", True),
        ("Para comenzar, sigue la ", ".", True),
        ("El ejemplo es local. Utiliza la ", ".", False),
        ("Install the tools using the\n", ".", True),
        ("Install the tools\nusing the ", ".", True),
        ("Instala las herramientas\nsiguiendo la ", ".", True),
        ("Instala el entorno siguiendo la ", ".", True),
        ("For optional examples, complete the ", ".", False),
        ("Before you begin, do not follow the ", ".", False),
        ("Para probar, no sigas la ", ".", False),
        ("If possible, follow the ", ".", False),
        ("For the demo, complete the ", " only when needed.", False),
        ("Para probar, sigue la ", " solo cuando sea necesario.", False),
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


def test_introductory_link_is_outside_setup_span():
    intro = "To run the [demo](demo.md), "
    action = "complete the [setup](install.md)"
    text = intro + action
    assert dependency_span(text, text.index("[setup]"), len(text)) == {
        "start": len(intro),
        "end": len(text),
        "reason": "setup_instruction",
    }
