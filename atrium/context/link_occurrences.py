"""Resolve markdown and wiki links to safe indexed note identifiers."""

import posixpath
import re
from itertools import islice
from pathlib import PurePosixPath
from urllib.parse import unquote

from atrium.context.note_path import note_path

# shortcut: only a fence closed inside the same chunk is masked; a block the
# chunker split apart needs fence state carried across chunks to be recognized.
_FENCED = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[`~]*[ \t\r]*$", re.MULTILINE | re.DOTALL)


def link_occurrences(
    text: str, origin: str, *, warnings: set[str] | None = None
) -> list[tuple[int, int, tuple[str, ...]]]:
    """Return bounded relative/root candidate paths, with empty tuples for unsafe links."""
    targets: list[tuple[int, int, tuple[str, ...]]] = []
    pattern = r"\[\[([^\]\n]+)\]\](?!\()|(?<!!)\[[^\]\n]*\]\(<?([^\s)>]+)>?(?:\s+[^)]*)?\)"
    matches = re.finditer(pattern, _FENCED.sub(lambda fenced: " " * len(fenced[0]), text))
    for match in islice(matches, 50):
        raw = match.group(1) or match.group(2).partition("?")[0]
        target = unquote(raw.split("|", 1)[0].split("#", 1)[0])
        if not target:
            continue
        if ":" in target or "\\" in target or target.startswith("/") or "\x00" in target:
            targets.append((*match.span(), ()))
            continue
        if match.group(2) and target.endswith("/"):
            target += "index.md"
        elif not PurePosixPath(target).suffix:
            target += ".md"
        relative = note_path(posixpath.normpath(str(PurePosixPath(origin).parent / target)))
        root = note_path(posixpath.normpath(target))
        # A wiki inside the instance (`brain/`) writes `[[topics/x]]` from its
        # own root, so try the note's top directory as well.
        parts = PurePosixPath(origin).parts
        tree = note_path(posixpath.normpath(f"{parts[0]}/{target}")) if len(parts) > 1 else None
        paths = tuple(dict.fromkeys(path for path in (relative, root, tree) if path))
        targets.append((*match.span(), paths))
    if warnings is not None and next(matches, None) is not None:
        warnings.add("link_limit_reached")
    return targets
