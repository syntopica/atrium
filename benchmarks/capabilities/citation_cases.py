"""Reconstruct labeled Markdown links from fixed public repository revisions."""

import json
import posixpath
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path


def citation_cases(root: Path) -> Iterator[tuple[str, str, str, str, str | None]]:
    """Keep the original paragraph and select the first relative link on each labeled line."""
    manifest = json.loads(Path(__file__).with_suffix(".json").read_text())
    for repo, config in manifest.items():
        git = ["git", "-C", str(root / repo)]
        revision = config["revision"]
        for path, labels in config["files"].items():
            lines = subprocess.check_output(
                [*git, "show", f"{revision}:{path}"], text=True
            ).splitlines()
            for number, expected in labels.items():
                index = int(number) - 1
                match = re.search(r"\[[^\]\n]+\]\(([^)#]+\.md)(?:#[^)]*)?\)", lines[index])
                if match is None:
                    raise ValueError(f"Missing link in {repo}/{path}:{number}")
                dest = posixpath.normpath(posixpath.join(posixpath.dirname(path), match[1]))
                subprocess.run([*git, "cat-file", "-e", f"{revision}:{dest}"], check=True)
                start = end = index
                while start and lines[start - 1].strip():
                    start -= 1
                while end + 1 < len(lines) and lines[end + 1].strip():
                    end += 1
                yield path, dest, "\n".join(lines[start : end + 1]), match[0], expected
