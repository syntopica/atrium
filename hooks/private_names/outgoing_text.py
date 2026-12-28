"""Collect newly published material from every outgoing commit."""

import subprocess
from collections.abc import Iterator

from hooks.private_names.tag_messages import tag_messages


def outgoing_text(revisions: list[str]) -> Iterator[tuple[str, str]]:
    """Include intermediate commits and merge resolutions, independent of the checkout.

    PNG content is left out: a short pattern matches compressed pixels by chance.
    Its path is still checked, and ``check_push`` refuses anything but pixels in it.
    """
    for message in tag_messages(revisions[0].rpartition("..")[2]):
        yield "tag messages", message
    log = ["git", "log", "--no-color", "--no-notes", "--diff-merges=first-parent", "--root"]
    for area, flags, paths in (
        ("messages", ["--format=%B"], []),
        ("paths", ["--format=", "--name-only", "-z", "--diff-filter=ACMRT"], []),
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
                # A pathspec would otherwise drop merged side branches from the walk.
                "--full-history",
                "--sparse",
            ],
            [":(top,exclude,icase)*.png"],
        ),
    ):
        result = subprocess.run(
            [*log, *flags, *revisions, "--", *paths], capture_output=True, check=True
        )
        output = result.stdout.decode("utf-8", errors="replace")
        if area == "added lines":
            output = "\n".join(line[1:] for line in output.split("\n") if line.startswith("+"))
        yield area, output.replace("\0", "\n")
