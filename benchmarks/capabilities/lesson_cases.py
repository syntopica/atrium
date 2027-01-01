"""Index pinned lesson documents and bind labels to individual source offsets."""

import hashlib
import re
import sqlite3
import subprocess
from pathlib import Path

from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


def lesson_cases(
    db: sqlite3.Connection, repo: Path, language: str
) -> tuple[tuple[str, str], dict[tuple[str, int, int], tuple[str, str]]]:
    """Keep repeated links distinct by matching the original and chunked sequences."""
    pin = "f0de570ad689264df1af32b379bc1c1fce498363"
    git = ["git", "-C", str(repo)]
    tree = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", pin], text=True)
    prefix = {"en": "", "es": "translations/es/"}[language]
    instructions = {
        "01:124",
        "02:447",
        "04:305",
        "05:11",
        "07:223",
        "08:11",
        "09:8",
        "10:159",
        "14:66",
        "16:43",
    }
    controls = {"01:146", "15:185"}
    pattern = re.compile(r"\[[^\]\n]+\]\(\.\./00-course-setup/README\.md(?:#[^)]*)?\)")
    labels = {}
    destination = None
    for path in sorted(tree.splitlines()):
        if not re.fullmatch(prefix + r"\d\d-[^/]+/README\.md", path):
            continue
        raw = subprocess.check_output([*git, "show", f"{pin}:{path}"])
        text = raw.decode()
        name = "course/" + path.removeprefix(prefix)
        rows = list(
            to_note_records({"path": name, "text": text, "sha256": hashlib.sha256(raw).hexdigest()})
        )
        write_conversation(db, name, rows)
        if name == "course/00-course-setup/README.md":
            destination = (rows[0].record_id, rows[0].source_sha256)
            continue
        chunks = ((row.record_id, hit) for row in rows for hit in pattern.finditer(row.text))
        for original, (key, hit) in zip(pattern.finditer(text), chunks, strict=True):
            if original[0] != hit[0]:
                raise ValueError(f"Link order changed in {path}")
            line = text.count("\n", 0, original.start()) + 1
            ref = f"{path[len(prefix) :][:2]}:{line}"
            group = (
                "instruction"
                if ref in instructions
                else "navigation"
                if ref in controls
                else "other"
            )
            labels[key, hit.start(), hit.end()] = (ref, group)
    if not destination or not (instructions | controls) <= {ref for ref, _ in labels.values()}:
        raise ValueError("Incomplete pinned lesson fixtures")
    return destination, labels
