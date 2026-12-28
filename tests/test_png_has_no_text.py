"""Tracked PNG files carry pixels only, because the private name guard skips them."""

import subprocess
from pathlib import Path

from hooks.private_names.is_pixels_only_png import is_pixels_only_png


def test_tracked_png_files_have_no_text_chunk() -> None:
    root = Path(__file__).resolve().parents[1]
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", ":(icase)*.png"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    for name in filter(None, listed.stdout.split("\0")):
        assert is_pixels_only_png((root / name).read_bytes()), f"{name} holds more than pixels"
