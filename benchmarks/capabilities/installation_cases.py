"""Bind hand-labeled installation references to full indexed documents."""

import hashlib
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

from atrium.ingest.to_note_records import to_note_records
from atrium.store.write_conversation import write_conversation


def installation_cases(
    db: sqlite3.Connection, repo: Path, root: str, config: dict[str, Any]
) -> tuple[tuple[str, str], dict[tuple[str, int, int], tuple[str, bool]]]:
    """Verify one marker per labeled line, including repeated links in one document."""
    pattern = re.compile(
        r"\[[^\]\n]+\]\((?:\.\.?/)*(?:tutorial/(?:index\.md)?|installation)(?:#[^)]*)?\)"
    )
    labels = {}
    for path in [config["destination"], *config["sources"]]:
        raw = subprocess.check_output(
            ["git", "-C", str(repo), "show", f"{config['revision']}:{root}/{path}"]
        )
        name = "course/" + path
        text = raw.decode()
        rows = list(
            to_note_records({"path": name, "text": text, "sha256": hashlib.sha256(raw).hexdigest()})
        )
        write_conversation(db, name, rows)
        if path == config["destination"]:
            pin = (rows[0].record_id, rows[0].source_sha256)
            continue
        found = ((row.record_id, m) for row in rows for m in pattern.finditer(row.text))
        expected = config["sources"][path]
        for original, (key, hit) in zip(pattern.finditer(text), found, strict=True):
            number = str(1 + text.count("\n", 0, original.start()))
            if original[0] != hit[0] or number not in expected:
                raise ValueError(f"Unexpected reference in {path}:{number}")
            labels[key, hit.start(), hit.end()] = (f"{path}:{number}", expected[number])
    if len(labels) != sum(map(len, config["sources"].values())):
        raise ValueError("Incomplete installation fixtures")
    return pin, labels
