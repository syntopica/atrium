"""Catch undocumented commands and flags before release."""

from pathlib import Path

from cli_reference import cli_reference


def test_cli_reference(monkeypatch):
    monkeypatch.setenv("COLUMNS", "96")
    monkeypatch.setenv("NO_COLOR", "1")
    reference = Path(__file__).resolve().parents[1] / "docs" / "cli.md"
    published = reference.read_text().split("<!-- generated help -->\n\n", 1)[1]
    assert published.split() == cli_reference().split(), (
        "Regenerate docs/cli.md from tests/cli_reference.py"
    )
