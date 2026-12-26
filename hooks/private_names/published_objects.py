"""Ask a push destination which commits it already holds."""

import subprocess


def published_objects(url: str) -> list[str]:
    """Return advertised commits and tags present here, or nothing when the destination is unknown.

    Remote-tracking refs are not used: they stay behind when a remote changes its URL.
    """
    if not url:
        return []
    listed = subprocess.run(
        ["git", "ls-remote", "--", url], capture_output=True, text=True, check=False
    )
    if listed.returncode:
        return []
    found = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"],
        input="".join(line.split()[0] + "\n" for line in listed.stdout.splitlines()),
        capture_output=True,
        text=True,
        check=True,
    )
    pairs = [line.split() for line in found.stdout.splitlines()]
    return [oid for oid, kind in pairs if kind in ("commit", "tag")]
