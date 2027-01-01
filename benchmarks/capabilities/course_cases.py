"""Select literal query-bearing links whose targets exist at the pinned revision."""

import posixpath
import re
import subprocess
from collections.abc import Iterator


def course_cases(
    git: list[str], pin: str, paths: set[str], prefix: str
) -> Iterator[tuple[str, str, str, int, tuple[str, int]]]:
    """Supply three preceding lines and the exact offset for each occurrence."""
    for path in sorted(paths):
        if not re.fullmatch(prefix + r"\d\d-[^/]+/README\.md", path):
            continue
        raw = subprocess.check_output([*git, "show", f"{pin}:{path}"], text=True)
        lines = raw.splitlines()
        for number, line in enumerate(lines, 1):
            for match in re.finditer(r"(?<!!)\[[^\]]+\]\(([^):?# ]+\.md)\?[^)]*\)", line):
                dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), match[1]))
                if dest not in paths:
                    continue
                key = (path[len(prefix) :][:2], number)
                before = "\n".join(lines[max(0, number - 4) : number - 1])
                text = before + "\n" + line
                yield path, dest, text, len(before) + 1 + match.start(), key
