"""Check installation prerequisites without marking descriptive links."""

import pytest

from atrium.reviewed.dependency_span import dependency_span


@pytest.mark.parametrize(
    ("before", "label", "after", "expected"),
    [
        ("After ", "installing the SDK", ", run the demo.", True),
        ("Después de ", "instalar el cliente", ", ejecuta el ejemplo.", True),
        ("After you've ", "installed the package", ", you can continue.", True),
        ("Create a virtual environment and perform an ", "editable install", ".", True),
        ("Perform a ", "local install", ".", True),
        ("Activate the environment and perform a ", "clean install", ".", True),
        ("Create a folder and do not perform a ", "local install", ".", False),
        ("After ", "installing the SDK", "?", False),
        ("After ", "installing the SDK", ", did it work?", False),
        ("After ", "installing the SDK", ", optionally run the demo.", False),
        ("After ", "installing the SDK", ", run it if needed.", False),
        ("Do not perform an ", "editable install", ".", False),
        ("Read about ", "installing the SDK", ".", False),
        ("After ", "installation notes", ", check the FAQ.", False),
        ("Después de ", "instalar el cliente", ", puedes omitir este paso si quieres.", False),
    ],
)
def test_installation_step(before, label, after, expected):
    head = "Introduction. "
    link = f"[{label}](guide.md)"
    start = len(head + before)
    span = dependency_span(head + before + link + after, start, start + len(link))
    if expected:
        assert span == {"start": len(head), "end": start + len(link), "reason": "setup_instruction"}
    else:
        assert span is None
