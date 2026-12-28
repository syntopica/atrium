"""Give a copied refresh script the interpreter it asks its own checkout for."""

import sys
from pathlib import Path


def fake_engine_python(engine: Path) -> None:
    """Write ``.venv/bin/python`` under ``engine``, running this checkout's code."""
    python = engine / ".venv/bin/python"
    python.parent.mkdir(parents=True, exist_ok=True)
    repository = Path(__file__).parents[1]
    python.write_text(f'#!/bin/sh\nPYTHONPATH="{repository}" exec "{sys.executable}" "$@"\n')
    python.chmod(0o700)
