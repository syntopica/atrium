"""Every PNG blob the outgoing commits add, including ones later removed."""

import re
import subprocess
from collections.abc import Iterator

SUBMODULE_MODE = "160000"


def outgoing_png_blobs(revisions: list[str]) -> Iterator[bytes]:
    """Yield the content of each ``*.png`` path any outgoing commit introduces."""
    listed = subprocess.run(
        [
            "git",
            "log",
            "--no-color",
            "--format=",
            "--raw",
            "--no-abbrev",
            "--no-renames",
            "--diff-merges=first-parent",
            "--root",
            "--full-history",
            "--sparse",
            "--diff-filter=ACMRT",
            *revisions,
            "--",
            ":(top,icase)*.png",
        ],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8", errors="replace")
    entries = re.findall(r":\d{6} (\d{6}) [0-9a-f]+ ([0-9a-f]+) ", listed)
    for blob in {oid for mode, oid in entries if mode != SUBMODULE_MODE}:
        yield subprocess.run(
            ["git", "cat-file", "blob", blob], capture_output=True, check=True
        ).stdout
