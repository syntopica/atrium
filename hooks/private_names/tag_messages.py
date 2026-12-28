"""Read what annotated tags publish, which ``git log`` never shows."""

import subprocess
from collections.abc import Iterator


def tag_messages(tip: str) -> Iterator[str]:
    """Yield name and message of ``tip`` and of every tag it points through.

    The tagger line is left out, as commit author lines are.
    """
    while (
        subprocess.run(
            ["git", "cat-file", "-t", tip], capture_output=True, check=True
        ).stdout.strip()
        == b"tag"
    ):
        content = subprocess.run(
            ["git", "cat-file", "tag", tip], capture_output=True, check=True
        ).stdout.decode("utf-8", errors="replace")
        headers, _, message = content.partition("\n\n")
        fields = dict(line.split(" ", 1) for line in headers.splitlines())
        yield f"{fields['tag']}\n{message}"
        tip = fields["object"]
