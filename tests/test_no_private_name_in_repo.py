"""Keep private project and account names out of this public repository.

The pattern list lives in the private instance, not here: a denylist of client
names published beside the code it protects tells a reader exactly what to look
for in the history. `SYNTOPICA_PERSONAL_DATA_PATTERNS` points at it, and an
unset variable skips, so a contributor can run the suite without one. A skipped
scan is not clearance. Pre-push separately enforces a valid list for every
update, using the configured instance when the variable is unset.
"""

import os
import subprocess
from pathlib import Path

import pytest

from hooks.private_names.private_patterns import private_patterns


def test_no_private_name_in_tracked_files() -> None:
    patterns = os.environ.get("SYNTOPICA_PERSONAL_DATA_PATTERNS")
    if not patterns:
        pytest.skip("SYNTOPICA_PERSONAL_DATA_PATTERNS is unset")
    root = Path(__file__).resolve().parents[1]
    private_patterns()
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True, check=True
    )
    # Compressed pixels match short patterns by chance; test_png_has_no_text covers them.
    files = [
        name
        for name in listed.stdout.split("\0")
        if name and not name.lower().endswith(".png") and (root / name).exists()
    ]
    assert files, "no tracked files to scan: the guard would pass vacuously"
    found = subprocess.run(
        ["rg", "-a", "-l", "-i", "-f", patterns, "--", *files],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if found.returncode not in (0, 1):
        pytest.fail("Private name scan failed.")
    matches = sorted(found.stdout.splitlines())
    if matches:
        pytest.fail(f"Private names in {len(matches)} files.")
