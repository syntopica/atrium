"""Tracked PNG files carry pixels only, because the private name guard skips them."""

import struct
import subprocess
from pathlib import Path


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
        data = (root / name).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n"), f"{name} is not a PNG"
        offset = 8
        while offset < len(data):
            length, kind = struct.unpack(">I4s", data[offset : offset + 8])
            assert kind in {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}, f"{name} has {kind!r}"
            offset += 12 + length
