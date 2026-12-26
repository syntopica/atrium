"""Collect newly published material from every outgoing commit."""

import subprocess
from collections.abc import Iterator


def outgoing_text(revisions: list[str]) -> Iterator[tuple[str, str]]:
    """Include intermediate commits and merge resolutions, independent of the checkout."""
    log = ["git", "log", "--no-color", "--no-notes", "--diff-merges=first-parent", "--root"]
    for area, flags in (
        ("messages", ["--format=%B"]),
        ("paths", ["--format=", "--name-only", "-z", "--diff-filter=ACMRT"]),
        (
            "added lines",
            [
                "--format=",
                "--text",
                "--no-textconv",
                "--no-ext-diff",
                "--unified=0",
                "--find-renames=100%",
                "--output-indicator-new=+",
            ],
        ),
    ):
        result = subprocess.run([*log, *flags, *revisions, "--"], capture_output=True, check=True)
        output = result.stdout.decode("utf-8", errors="replace")
        if area == "added lines":
            output = "\n".join(line[1:] for line in output.split("\n") if line.startswith("+"))
        yield area, output.replace("\0", "\n")
