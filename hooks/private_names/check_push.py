"""Reject private names even on a backlog-only push."""

import subprocess
import sys
from collections.abc import Iterable

from hooks.private_names.is_pixels_only_png import is_pixels_only_png
from hooks.private_names.outgoing_png_blobs import outgoing_png_blobs
from hooks.private_names.outgoing_text import outgoing_text
from hooks.private_names.private_patterns import private_patterns
from hooks.private_names.push_ranges import push_ranges


def check_push(lines: Iterable[str], url: str = "") -> None:
    """Check all pushed ranges without printing matching names, paths or text."""
    patterns = private_patterns()
    for revisions in push_ranges(lines, url):
        for area, text in outgoing_text(revisions):
            if any(pattern.search(text) for pattern in patterns):
                raise ValueError(f"Private name in outgoing {area} ({revisions[0]}).")
        if not all(map(is_pixels_only_png, outgoing_png_blobs(revisions))):
            raise ValueError(f"PNG with more than pixels in outgoing commits ({revisions[0]}).")


if __name__ == "__main__":
    try:
        check_push(sys.stdin, *sys.argv[1:2])
    except (ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
